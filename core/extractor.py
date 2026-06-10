from __future__ import annotations

import asyncio
import json
from pathlib import Path

from pydantic import ValidationError

from .llm import chat, get_model, render, strip_codeblock
from .pdf_loader import PaperText
from .schemas import AnalysisOutput, PaperMeta, Relation

MAX_CHARS_PER_PAPER = 12000


def _load_prompt(name: str) -> str:
    return (Path(__file__).parent.parent / "prompts" / name).read_text(encoding="utf-8")


def _truncate(pt: PaperText) -> str:
    text = pt.text_with_page_markers()
    return text[:MAX_CHARS_PER_PAPER] + "\n...(以降省略)..." if len(text) > MAX_CHARS_PER_PAPER else text


async def _extract_pair(
    paper_a: PaperText,
    paper_b: PaperText,
    axis: str,
    model: str,
) -> list[Relation]:
    template = _load_prompt("relation_extract.txt")
    prompt = render(
        template,
        axis=axis,
        paper_a_id=paper_a.file_path.stem,
        paper_b_id=paper_b.file_path.stem,
        paper_a_text=_truncate(paper_a),
        paper_b_text=_truncate(paper_b),
    )
    raw = await chat(prompt, model=model, max_tokens=2048)
    data = json.loads(strip_codeblock(raw))

    relations: list[Relation] = []
    for item in data.get("relations", []):
        try:
            relations.append(Relation.model_validate(item))
        except ValidationError as e:
            print(f"  [WARN] バリデーション失敗(スキップ): {e.errors()[0]['msg']}")
    return relations


def _paper_meta(pt: PaperText) -> PaperMeta:
    return PaperMeta(
        paper_id=pt.file_path.stem,
        title=pt.file_path.stem,
        authors=[],
        file_path=str(pt.file_path),
    )


async def extract_relations(
    papers: list[PaperText],
    passing_pairs: list[tuple[PaperText, PaperText]],
    axis: str,
    model: str | None = None,
) -> AnalysisOutput:
    m = model or get_model()
    tasks = [_extract_pair(a, b, axis, m) for a, b in passing_pairs]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_relations: list[Relation] = []
    for (a, b), result in zip(passing_pairs, results):
        if isinstance(result, Exception):
            print(f"  [ERROR] ペア ({a.file_path.stem}, {b.file_path.stem}) の抽出失敗: {result}")
            continue
        all_relations.extend(result)

    return AnalysisOutput(
        axis=axis,
        papers=[_paper_meta(p) for p in papers],
        relations=all_relations,
    )
