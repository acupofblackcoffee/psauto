from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PagedText:
    page_number: int
    text: str


@dataclass
class PaperText:
    file_path: Path
    pages: list[PagedText]

    @property
    def full_text(self) -> str:
        return "\n".join(p.text for p in self.pages)

    def text_with_page_markers(self) -> str:
        parts = []
        for p in self.pages:
            parts.append(f"[PAGE {p.page_number}]\n{p.text}")
        return "\n".join(parts)


def load_pdf(path: Path) -> PaperText:
    """pdfplumber優先、失敗時はpypdfにフォールバック"""
    try:
        return _load_with_pdfplumber(path)
    except Exception:
        return _load_with_pypdf(path)


def _load_with_pdfplumber(path: Path) -> PaperText:
    import pdfplumber

    pages: list[PagedText] = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            text = _clean_text(text)
            if text.strip():
                pages.append(PagedText(page_number=i, text=text))
    if not pages:
        raise ValueError(f"pdfplumber: テキスト抽出結果が空です: {path}")
    return PaperText(file_path=path, pages=pages)


def _load_with_pypdf(path: Path) -> PaperText:
    from pypdf import PdfReader

    pages: list[PagedText] = []
    reader = PdfReader(str(path))
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = _clean_text(text)
        if text.strip():
            pages.append(PagedText(page_number=i, text=text))
    if not pages:
        raise ValueError(f"pypdf: テキスト抽出結果が空です: {path}")
    return PaperText(file_path=path, pages=pages)


def _clean_text(text: str) -> str:
    # 連続空白を圧縮、制御文字除去
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r" {3,}", "  ", text)
    return text.strip()


def extract_citations(text: str) -> list[str]:
    """本文中の引用パターン(著者年号形式・番号形式)を抽出"""
    patterns = [
        r"\([A-Z][a-z]+(?:\s+(?:et al\.?|&\s*[A-Z][a-z]+))?,\s*\d{4}\)",  # (Smith, 2020)
        r"\[[0-9,\s]+\]",  # [1], [1,2,3]
    ]
    found = []
    for pat in patterns:
        found.extend(re.findall(pat, text))
    return list(set(found))
