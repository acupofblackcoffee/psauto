"""Phase 1 のオーケストレーション層。

CLIインターフェースからもFastAPIサーバーからも呼べるよう、
対話処理を含まない純粋な非同期関数として実装する。
進捗はコールバック(progress_cb)で外部に通知する。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Awaitable, Callable

from .extractor import extract_relations
from .filter import filter_pairs
from .llm import chat, get_model, render, strip_codeblock
from .metadata import axes_overlap_keywords, collect_all_keywords, extract_all_metadata
from .pdf_loader import PaperText, load_pdf
from .schemas import AnalysisOutput, AxisCandidate, PaperMetadata

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"

# 進捗通知コールバック: (メッセージ) -> None / awaitable
ProgressCb = Callable[[str], None] | Callable[[str], Awaitable[None]]


async def _notify(cb: ProgressCb | None, message: str) -> None:
    if cb is None:
        return
    result = cb(message)
    if hasattr(result, "__await__"):
        await result


def _load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def load_papers(pdf_paths: list[Path]) -> list[PaperText]:
    return [load_pdf(p) for p in pdf_paths]


# ── メタデータ ─────────────────────────────────────────────────────────────

async def run_metadata(
    papers: list[PaperText],
    model: str | None = None,
    progress_cb: ProgressCb | None = None,
) -> list[PaperMetadata]:
    await _notify(progress_cb, "メタデータを抽出中(APA・アブスト・キーワード)...")
    return await extract_all_metadata(papers, model=model or get_model())


# ── 分析軸の候補生成 ───────────────────────────────────────────────────────

def _papers_summary(papers: list[PaperText]) -> str:
    lines = []
    for pt in papers:
        preview = pt.pages[0].text[:200].replace("\n", " ") if pt.pages else ""
        lines.append(f"- {pt.file_path.stem}: {preview}...")
    return "\n".join(lines)


async def _suggest_axes(papers_summary: str, model: str) -> list[dict]:
    prompt = render(_load_prompt("axis_suggest.txt"), papers_summary=papers_summary)
    raw = await chat(prompt, model=model, max_tokens=512)
    return json.loads(strip_codeblock(raw)).get("candidates", [])


async def _suggest_alt_axes(
    all_keywords: list[str], excluded: list[dict], kept: list[dict], model: str
) -> list[dict]:
    prompt = render(
        _load_prompt("axis_suggest_alt.txt"),
        all_keywords=", ".join(all_keywords),
        excluded_axes="\n".join(f"- {c['axis']}" for c in excluded),
        kept_axes="\n".join(f"- {c['axis']}" for c in kept) or "(なし)",
    )
    raw = await chat(prompt, model=model, max_tokens=512)
    return json.loads(strip_codeblock(raw)).get("alternatives", [])


async def suggest_axis_candidates(
    papers: list[PaperText],
    metadata_list: list[PaperMetadata],
    model: str | None = None,
    progress_cb: ProgressCb | None = None,
) -> list[AxisCandidate]:
    """分析軸の候補を提案する。論文キーワードと重複する軸は代替軸に差し替える。"""
    m = model or get_model()
    await _notify(progress_cb, "分析軸の候補を生成中...")

    all_keywords = collect_all_keywords(metadata_list)
    candidates = await _suggest_axes(_papers_summary(papers), m)
    kept, excluded = axes_overlap_keywords(candidates, all_keywords)

    result: list[AxisCandidate] = [
        AxisCandidate(axis=c["axis"], rationale=c.get("rationale", "")) for c in kept
    ]

    if excluded:
        await _notify(
            progress_cb,
            f"{len(excluded)}件の候補がキーワードと重複 → 代替軸を生成中...",
        )
        alt = await _suggest_alt_axes(all_keywords, excluded, kept, m)
        result.extend(
            AxisCandidate(axis=c["axis"], rationale=c.get("rationale", ""), overlaps_keyword=True)
            for c in alt
        )

    return result


# ── 関係抽出(フィルタ + 抽出) ────────────────────────────────────────────

async def run_extraction(
    papers: list[PaperText],
    axis: str,
    metadata_list: list[PaperMetadata],
    model: str | None = None,
    skip_filter: bool = False,
    progress_cb: ProgressCb | None = None,
) -> AnalysisOutput:
    m = model or get_model()

    if not skip_filter:
        await _notify(progress_cb, "引用フィルタを実行中...")
        passing_pairs = await filter_pairs(papers, model=m)
    else:
        passing_pairs = [
            (papers[i], papers[j])
            for i in range(len(papers))
            for j in range(i + 1, len(papers))
        ]

    if not passing_pairs:
        await _notify(progress_cb, "引用関係のあるペアが見つかりませんでした。")
        return AnalysisOutput(
            axis=axis,
            papers=[],
            paper_metadata=metadata_list,
            relations=[],
        )

    await _notify(progress_cb, f"関係を抽出中({len(passing_pairs)}ペア並列)...")
    result = await extract_relations(papers, passing_pairs, axis, model=m)
    result.paper_metadata = metadata_list
    return result
