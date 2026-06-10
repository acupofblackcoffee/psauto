from __future__ import annotations

import asyncio
import json
from pathlib import Path

from .llm import chat, get_model, render, strip_codeblock
from .pdf_loader import PaperText

EXCERPT_CHARS = 3000


def _load_prompt(name: str) -> str:
    return (Path(__file__).parent.parent / "prompts" / name).read_text(encoding="utf-8")


async def _check_citation_pair(
    paper_a: PaperText,
    paper_b: PaperText,
    model: str,
) -> dict:
    template = _load_prompt("citation_filter.txt")

    def excerpt(pt: PaperText) -> str:
        full = pt.text_with_page_markers()
        if len(full) <= EXCERPT_CHARS:
            return full
        half = EXCERPT_CHARS // 2
        return full[:half] + "\n...(中略)...\n" + full[-half:]

    prompt = render(
        template,
        paper_a_id=paper_a.file_path.stem,
        paper_b_id=paper_b.file_path.stem,
        paper_a_excerpt=excerpt(paper_a),
        paper_b_excerpt=excerpt(paper_b),
    )
    raw = await chat(prompt, model=model, max_tokens=256)
    return json.loads(strip_codeblock(raw))


async def filter_pairs(
    papers: list[PaperText],
    model: str | None = None,
) -> list[tuple[PaperText, PaperText]]:
    """引用関係があるペアのみ返す。並列実行。"""
    m = model or get_model()
    pairs = [
        (papers[i], papers[j])
        for i in range(len(papers))
        for j in range(i + 1, len(papers))
    ]

    tasks = [_check_citation_pair(a, b, m) for a, b in pairs]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    passing: list[tuple[PaperText, PaperText]] = []
    for (a, b), result in zip(pairs, results):
        if isinstance(result, Exception):
            passing.append((a, b))  # 失敗時は安全側に倒して通過
            continue
        if result.get("has_citation", False):
            passing.append((a, b))

    return passing
