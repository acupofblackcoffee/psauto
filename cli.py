"""psauto CLI エントリーポイント"""
from __future__ import annotations

import asyncio
import json
import os
from collections import Counter
from pathlib import Path

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from core.extractor import extract_relations
from core.filter import filter_pairs
from core.llm import chat, get_model, render, strip_codeblock
from core.metadata import (
    axes_overlap_keywords,
    collect_all_keywords,
    extract_all_metadata,
)
from core.pdf_loader import load_pdf
from core.schemas import PaperMetadata

load_dotenv()
console = Console()

PROMPTS_DIR = Path(__file__).parent / "prompts"


def _load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


async def _suggest_axes(papers_summary: str, model: str) -> list[dict]:
    prompt = render(_load_prompt("axis_suggest.txt"), papers_summary=papers_summary)
    raw = await chat(prompt, model=model, max_tokens=512)
    return json.loads(strip_codeblock(raw)).get("candidates", [])


async def _suggest_alt_axes(
    all_keywords: list[str],
    excluded: list[dict],
    kept: list[dict],
    model: str,
) -> list[dict]:
    prompt = render(
        _load_prompt("axis_suggest_alt.txt"),
        all_keywords=", ".join(all_keywords),
        excluded_axes="\n".join(f"- {c['axis']}" for c in excluded),
        kept_axes="\n".join(f"- {c['axis']}" for c in kept) or "(なし)",
    )
    raw = await chat(prompt, model=model, max_tokens=512)
    return json.loads(strip_codeblock(raw)).get("alternatives", [])


def _papers_summary(paper_texts) -> str:
    lines = []
    for pt in paper_texts:
        preview = pt.pages[0].text[:200].replace("\n", " ") if pt.pages else ""
        lines.append(f"- {pt.file_path.stem}: {preview}...")
    return "\n".join(lines)


# ── 出力 ───────────────────────────────────────────────────────────────────

def _output_metadata_markdown(metadata_list: list[PaperMetadata], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    lines = ["# 論文メタデータ一覧\n"]
    for m in metadata_list:
        lines.append(f"## {m.paper_id}\n")
        if m.apa:
            lines.append(f"**APA形式**\n> {m.apa}\n")
        if m.abstract:
            lines.append(f"**アブストラクト**\n{m.abstract}\n")
        kw_label = "キーワード(推定)" if m.keywords_inferred else "キーワード"
        if m.keywords:
            lines.append(f"**{kw_label}**: {', '.join(m.keywords)}\n")
        lines.append("---\n")
    out = output_dir / "metadata.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def _output_json(result, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "relations.json"
    out.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return out


def _output_markdown(result, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"# 文献間関係マップ\n", f"**分析軸**: {result.axis}\n"]
    explicit = result.explicit_relations()
    inferred = result.inferred_relations()

    lines.append(f"## [明示] 関係 ({len(explicit)}件)\n")
    for r in explicit:
        lines.append(f"### {r.source_paper_id} → {r.target_paper_id} ({r.relation_type})")
        lines.append(f"- **内容**: {r.description}")
        lines.append(f"- **根拠**: {r.page_ref} 「{r.quote}」")
        if r.term_mismatch:
            tm = r.term_mismatch
            lines.append(f"- **用語対応**: 『{tm.term_in_source}』 ↔ 『{tm.term_in_target}』({tm.pattern})")
        lines.append("")

    lines.append(f"## [推定] 関係 ({len(inferred)}件)\n")
    for r in inferred:
        lines.append(f"### {r.source_paper_id} → {r.target_paper_id} ({r.relation_type})")
        lines.append(f"- **内容**: {r.description}")
        lines.append(f"- **推論**: {r.reasoning}")
        if r.term_mismatch:
            tm = r.term_mismatch
            lines.append(f"- **用語対応**: 『{tm.term_in_source}』 ↔ 『{tm.term_in_target}』({tm.pattern})")
        lines.append("")

    out = output_dir / "relations.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


# ── メイン処理 ─────────────────────────────────────────────────────────────

async def _run(
    pdf_paths: list[Path],
    axis: str | None,
    output_dir: Path,
    skip_filter: bool,
    model: str,
):
    console.print(f"\n[dim]使用モデル: {model}[/dim]")

    # 1. PDF読み込み
    console.print(f"\n[bold]PDFを読み込んでいます... ({len(pdf_paths)}本)[/bold]")
    paper_texts = []
    for path in pdf_paths:
        console.print(f"  読み込み中: {path.name}")
        pt = load_pdf(path)
        console.print(f"    → {len(pt.pages)}ページ抽出")
        paper_texts.append(pt)

    # 2. メタデータ抽出(全論文並列)
    console.print("\n[bold]メタデータを抽出中... (全論文並列)[/bold]")
    metadata_list = await extract_all_metadata(paper_texts, model=model)

    meta_table = Table(title="論文メタデータ", show_header=True)
    meta_table.add_column("ID")
    meta_table.add_column("タイトル")
    meta_table.add_column("年", justify="right")
    meta_table.add_column("キーワード")
    for m in metadata_list:
        kw_str = ", ".join(m.keywords[:4]) + (" (推定)" if m.keywords_inferred else "")
        meta_table.add_row(m.paper_id, (m.title or "—")[:40], str(m.year) if m.year else "—", kw_str or "—")
    console.print(meta_table)

    all_keywords = collect_all_keywords(metadata_list)
    meta_md_path = _output_metadata_markdown(metadata_list, output_dir)
    console.print(f"  メタデータ保存: {meta_md_path}")

    # 3. 分析軸の決定
    if not axis:
        console.print("\n[bold]分析軸の候補を生成中...[/bold]")
        candidates = await _suggest_axes(_papers_summary(paper_texts), model)
        kept, excluded = axes_overlap_keywords(candidates, all_keywords)

        if excluded:
            console.print(f"\n  [yellow]{len(excluded)}つの候補がキーワードと重複 → 代替軸を生成中...[/yellow]")
            console.print(f"  (除外: {', '.join(c['axis'] for c in excluded)})")
            alt_axes = await _suggest_alt_axes(all_keywords, excluded, kept, model)
            final_candidates = kept + alt_axes
        else:
            final_candidates = candidates

        console.print("\n分析軸の候補:")
        for i, c in enumerate(final_candidates, 1):
            console.print(f"  [{i}] {c['axis']} — {c['rationale']}")
        console.print(f"  [{len(final_candidates) + 1}] 手動入力")

        choice = click.prompt(f"選択 (1-{len(final_candidates) + 1})", type=int, default=1)
        if choice == len(final_candidates) + 1:
            axis = click.prompt("分析軸を入力してください")
        else:
            choice = max(1, min(choice, len(final_candidates)))
            axis = final_candidates[choice - 1]["axis"]

    console.print(f"\n[green]分析軸: {axis}[/green]")

    # 4. 引用フィルタ(Stage 1)
    if not skip_filter:
        console.print("\n[bold]引用フィルタを実行中...[/bold]")
        passing_pairs = await filter_pairs(paper_texts, model=model)
        total_pairs = len(paper_texts) * (len(paper_texts) - 1) // 2
        console.print(f"  {total_pairs}ペア中 {len(passing_pairs)}ペアが通過")
    else:
        passing_pairs = [
            (paper_texts[i], paper_texts[j])
            for i in range(len(paper_texts))
            for j in range(i + 1, len(paper_texts))
        ]
        console.print(f"  フィルタスキップ: {len(passing_pairs)}ペア全数処理")

    if not passing_pairs:
        console.print("[yellow]引用関係のあるペアが見つかりませんでした。--skip-filterで全ペアを処理できます。[/yellow]")
        return

    # 5. 関係抽出(Stage 2)
    console.print(f"\n[bold]関係を抽出中... ({len(passing_pairs)}ペア並列)[/bold]")
    result = await extract_relations(paper_texts, passing_pairs, axis, model=model)
    result.paper_metadata = metadata_list

    # 6. 出力
    json_path = _output_json(result, output_dir)
    md_path = _output_markdown(result, output_dir)

    console.print()
    rel_table = Table(title="関係抽出結果", show_header=True)
    rel_table.add_column("タグ")
    rel_table.add_column("件数", justify="right")
    rel_table.add_column("関係タイプ内訳")
    explicit = result.explicit_relations()
    inferred = result.inferred_relations()
    ec = Counter(r.relation_type for r in explicit)
    ic = Counter(r.relation_type for r in inferred)
    rel_table.add_row("[明示]", str(len(explicit)), ", ".join(f"{k}:{v}" for k, v in ec.items()))
    rel_table.add_row("[推定]", str(len(inferred)), ", ".join(f"{k}:{v}" for k, v in ic.items()))
    console.print(rel_table)

    console.print(Panel(
        f"[green]メタデータ:[/green] {meta_md_path}\n"
        f"[green]関係JSON:[/green]  {json_path}\n"
        f"[green]関係MD:[/green]    {md_path}",
        title="出力ファイル",
    ))


@click.command()
@click.argument("pdfs", nargs=-1, type=click.Path(exists=True, path_type=Path))
@click.option("--axis", "-a", default=None, help="分析軸(省略時は候補を提案)")
@click.option("--output", "-o", default="output", type=click.Path(path_type=Path), help="出力ディレクトリ")
@click.option("--skip-filter", is_flag=True, default=False, help="引用フィルタをスキップして全ペアを処理")
@click.option("--model", "-m", default=None, help="使用するモデル(例: openai/gpt-4o, gemini/gemini-1.5-pro)")
def main(pdfs: tuple[Path, ...], axis: str | None, output: Path, skip_filter: bool, model: str | None):
    """文献間の関係構造を抽出するCLIツール

    \b
    モデル指定例:
      anthropic/claude-sonnet-4-6  (デフォルト)
      openai/gpt-4o
      gemini/gemini-1.5-pro
      azure/gpt-4o

    \b
    例:
      psauto paper1.pdf paper2.pdf --axis "時間軸の扱い"
      psauto paper1.pdf paper2.pdf --model openai/gpt-4o
    """
    if len(pdfs) < 2:
        console.print("[red]PDFは2本以上指定してください。[/red]")
        raise SystemExit(1)
    if len(pdfs) > 10:
        console.print("[red]PDFは10本以内で指定してください。[/red]")
        raise SystemExit(1)

    # --model > 環境変数 PSAUTO_MODEL > デフォルト の優先順位
    if model:
        os.environ["PSAUTO_MODEL"] = model
    resolved_model = get_model()

    asyncio.run(_run(list(pdfs), axis, output, skip_filter, resolved_model))


if __name__ == "__main__":
    main()
