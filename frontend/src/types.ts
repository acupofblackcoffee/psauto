// バックエンド core/schemas.py のミラー(必要な部分のみ)

export type EvidenceTag = "明示" | "推定";
export type RelationType = "応答" | "前提共有" | "用語不一致";
export type VerificationStatus = "未検証" | "確認済み" | "棄却";
export type SessionStatus =
  | "作成済み"
  | "軸選択待ち"
  | "分析中"
  | "完了"
  | "失敗";

export interface TermMismatch {
  pattern: "同一語・異現象" | "異語・同一現象";
  term_in_source: string;
  term_in_target: string;
  description: string;
}

export interface Relation {
  id: string;
  source_paper_id: string;
  target_paper_id: string;
  relation_type: RelationType;
  evidence_tag: EvidenceTag;
  description: string;
  page_ref?: string | null;
  quote?: string | null;
  reasoning?: string | null;
  term_mismatch?: TermMismatch | null;
}

export interface PaperMetadata {
  paper_id: string;
  apa?: string | null;
  title?: string | null;
  year?: number | null;
  abstract?: string | null;
  keywords: string[];
  keywords_inferred: boolean;
}

export interface AxisCandidate {
  axis: string;
  rationale: string;
  overlaps_keyword: boolean;
}

export interface AnalysisOutput {
  axis: string;
  paper_metadata: PaperMetadata[];
  relations: Relation[];
}

export interface Session {
  id: string;
  status: SessionStatus;
  created_at: string;
  updated_at: string;
  pdf_filenames: string[];
  model: string;
  axis?: string | null;
  axis_candidates: AxisCandidate[];
  progress_message: string;
  error_message?: string | null;
  result?: AnalysisOutput | null;
  verification: Record<string, VerificationStatus>;
}

export interface SessionSummary {
  id: string;
  status: string;
  created_at: string;
  axis: string | null;
  pdf_count: number;
  inferred_count: number;
}

export interface ReviewItem {
  relation: Relation;
  status: VerificationStatus;
}

export interface ReviewList {
  axis: string | null;
  items: ReviewItem[];
}
