from __future__ import annotations

import asyncio
import json
from pathlib import Path

from .llm import chat, get_model, render, strip_codeblock
from .pdf_loader import PaperText
from .schemas import PaperMetadata

MAX_CHARS = 8000


def _load_prompt(name: str) -> str:
    return (Path(__file__).parent.parent / "prompts" / name).read_text(encoding="utf-8")


async def _extract_one(pt: PaperText, model: str) -> PaperMetadata:
    template = _load_prompt("metadata_extract.txt")
    text = pt.text_with_page_markers()
    prompt = render(template, paper_text=text[:MAX_CHARS])

    raw = await chat(prompt, model=model, max_tokens=1024)
    data = json.loads(strip_codeblock(raw))
    return PaperMetadata(
        paper_id=pt.file_path.stem,
        file_path=str(pt.file_path),
        apa=data.get("apa"),
        authors=data.get("authors") or [],
        year=data.get("year"),
        title=data.get("title"),
        journal=data.get("journal"),
        volume=data.get("volume"),
        issue=data.get("issue"),
        pages=data.get("pages"),
        doi=data.get("doi"),
        abstract=data.get("abstract"),
        keywords=data.get("keywords") or [],
        keywords_inferred=data.get("keywords_inferred", False),
    )


async def extract_all_metadata(
    papers: list[PaperText],
    model: str | None = None,
) -> list[PaperMetadata]:
    m = model or get_model()
    tasks = [_extract_one(pt, m) for pt in papers]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    metadata_list: list[PaperMetadata] = []
    for pt, result in zip(papers, results):
        if isinstance(result, Exception):
            print(f"  [WARN] {pt.file_path.stem} のメタデータ抽出失敗: {result}")
            metadata_list.append(PaperMetadata(paper_id=pt.file_path.stem, file_path=str(pt.file_path)))
        else:
            metadata_list.append(result)
    return metadata_list


def collect_all_keywords(metadata_list: list[PaperMetadata]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for m in metadata_list:
        for kw in m.keywords:
            if kw.lower() not in seen:
                seen.add(kw.lower())
                result.append(kw)
    return result


def axes_overlap_keywords(
    candidates: list[dict],
    all_keywords: list[str],
) -> tuple[list[dict], list[dict]]:
    kw_lower = [k.lower() for k in all_keywords]
    kept, excluded = [], []
    for c in candidates:
        axis = c["axis"].lower()
        overlaps = any(
            (kw in axis) or (axis in kw)
            for kw in kw_lower
            if len(kw) >= 3
        )
        (excluded if overlaps else kept).append(c)
    return kept, excluded
