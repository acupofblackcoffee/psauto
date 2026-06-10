from __future__ import annotations

import uuid
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class EvidenceTag(str, Enum):
    EXPLICIT = "明示"
    INFERRED = "推定"


class VerificationStatus(str, Enum):
    PENDING = "未検証"
    CONFIRMED = "確認済み"
    REJECTED = "棄却"


class TermMismatch(BaseModel):
    """用語の不一致エントリ"""
    pattern: Literal["同一語・異現象", "異語・同一現象"]
    term_in_source: str
    term_in_target: str
    description: str


class Relation(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    source_paper_id: str  # ファイル名ベース
    target_paper_id: str
    relation_type: Literal["応答", "前提共有", "用語不一致"]
    evidence_tag: EvidenceTag
    description: str

    # [明示] の場合に必須
    page_ref: str | None = None   # 例: "p.3" / "pp.5-6"
    quote: str | None = None      # 原文引用箇所(50字程度)

    # [推定] の場合に必須
    reasoning: str | None = None  # 推論過程 1〜2文

    # 用語不一致の詳細(relation_type=="用語不一致" のとき使用)
    term_mismatch: TermMismatch | None = None

    @model_validator(mode="after")
    def validate_evidence(self) -> "Relation":
        if self.evidence_tag == EvidenceTag.EXPLICIT:
            if not self.page_ref or not self.quote:
                raise ValueError("[明示]タグにはpage_refとquoteが必須です")
        if self.evidence_tag == EvidenceTag.INFERRED:
            if not self.reasoning:
                raise ValueError("[推定]タグにはreasoningが必須です")
        return self

    @model_validator(mode="after")
    def validate_no_summary_language(self) -> "Relation":
        banned = ["要約", "本研究の意義", "まとめると", "さらなる研究が必要",
                  "今後の課題", "を明らかにした", "貢献している"]
        text = " ".join(filter(None, [self.description, self.reasoning]))
        for word in banned:
            if word in text:
                raise ValueError(f"要約的定型文を含む出力は受理できません: '{word}'")
        return self


class PaperMeta(BaseModel):
    paper_id: str
    title: str
    authors: list[str]
    year: int | None = None
    file_path: str


class PaperMetadata(BaseModel):
    """PDFから抽出した書誌・アブスト・キーワード情報"""
    paper_id: str
    file_path: str

    # APA書誌情報
    apa: str | None = None
    authors: list[str] = []
    year: int | None = None
    title: str | None = None
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    doi: str | None = None

    # アブストラクト・キーワード
    abstract: str | None = None
    keywords: list[str] = []
    keywords_inferred: bool = False  # Trueの場合は本文から推定したキーワード


class ExtractionResult(BaseModel):
    paper_a: PaperMeta
    paper_b: PaperMeta
    relations: list[Relation]
    axis: str  # 分析軸


class AnalysisOutput(BaseModel):
    axis: str
    papers: list[PaperMeta]
    paper_metadata: list[PaperMetadata] = []
    relations: list[Relation]

    def explicit_relations(self) -> list[Relation]:
        return [r for r in self.relations if r.evidence_tag == EvidenceTag.EXPLICIT]

    def inferred_relations(self) -> list[Relation]:
        return [r for r in self.relations if r.evidence_tag == EvidenceTag.INFERRED]


# ── Phase 2: セッション・検証状態 ──────────────────────────────────────────

class SessionStatus(str, Enum):
    CREATED = "作成済み"        # PDFアップロード完了、未分析
    AWAITING_AXIS = "軸選択待ち"  # 軸候補を提示し、ユーザー選択待ち
    ANALYZING = "分析中"
    DONE = "完了"
    FAILED = "失敗"


class AxisCandidate(BaseModel):
    axis: str
    rationale: str
    overlaps_keyword: bool = False  # キーワードと重複したため代替提案された軸か


class Session(BaseModel):
    """1回の分析の単位。アップロードPDF群・分析軸・抽出結果・検証状態を保持する。"""
    id: str
    status: SessionStatus = SessionStatus.CREATED
    created_at: str
    updated_at: str

    # 入力
    pdf_filenames: list[str] = []  # papers/{session_id}/ 配下の保存ファイル名
    model: str = "anthropic/claude-sonnet-4-6"

    # 分析軸
    axis: str | None = None
    axis_candidates: list[AxisCandidate] = []

    # 進捗メッセージ(UIのポーリング表示用)
    progress_message: str = ""
    error_message: str | None = None

    # 抽出結果(分析完了後に設定)
    result: AnalysisOutput | None = None

    # 検証状態: relation_id -> VerificationStatus
    verification: dict[str, VerificationStatus] = {}

    def status_of(self, relation_id: str) -> VerificationStatus:
        return self.verification.get(relation_id, VerificationStatus.PENDING)
