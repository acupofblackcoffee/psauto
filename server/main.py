"""FastAPI ローカルサーバー。

検証リストUI(Phase 2)のバックエンド。
PDFアップロード → 分析(Phase 1エンジン) → [推定]関係の検証 を仲介する。
ローカル個人ツールのため認証は持たない。
"""
from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from core.llm import get_model
from core.schemas import Session, SessionStatus, VerificationStatus

from . import store, tasks

load_dotenv()

app = FastAPI(title="PSAUTO — 文献マッピングツール")

# Vite開発サーバー(localhost:5173)からのアクセスを許可
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── リクエスト/レスポンスモデル ───────────────────────────────────────────

class SetAxisRequest(BaseModel):
    axis: str


class SetVerificationRequest(BaseModel):
    status: VerificationStatus


class SessionSummary(BaseModel):
    id: str
    status: str
    created_at: str
    axis: str | None
    pdf_count: int
    inferred_count: int


def _summarize(s: Session) -> SessionSummary:
    inferred = len(s.result.inferred_relations()) if s.result else 0
    return SessionSummary(
        id=s.id,
        status=s.status.value,
        created_at=s.created_at,
        axis=s.axis,
        pdf_count=len(s.pdf_filenames),
        inferred_count=inferred,
    )


# ── エンドポイント ─────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "default_model": get_model()}


@app.get("/api/sessions")
async def list_sessions() -> list[SessionSummary]:
    return [_summarize(s) for s in store.list_sessions()]


@app.post("/api/sessions")
async def create_session(
    background: BackgroundTasks,
    files: list[UploadFile],
    axis: str | None = None,
    model: str | None = None,
):
    """PDFをアップロードしてセッションを作成し、メタデータ抽出+軸提案を開始する。"""
    pdfs = [f for f in files if f.filename and f.filename.lower().endswith(".pdf")]
    if len(pdfs) < 2:
        raise HTTPException(400, "PDFは2本以上必要です。")
    if len(pdfs) > 10:
        raise HTTPException(400, "PDFは10本以内にしてください。")

    session = store.create_session(model=model or get_model())
    if axis:
        session.axis = axis

    pdir = store.papers_dir(session.id)
    for f in pdfs:
        dest = pdir / f.filename
        dest.write_bytes(await f.read())
        session.pdf_filenames.append(f.filename)
    store.save(session)

    background.add_task(tasks.prepare_session, session.id)
    return {"session_id": session.id}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str) -> Session:
    session = store.load(session_id)
    if session is None:
        raise HTTPException(404, "セッションが見つかりません。")
    return session


@app.post("/api/sessions/{session_id}/axis")
async def set_axis(session_id: str, req: SetAxisRequest, background: BackgroundTasks) -> Session:
    """ユーザーが選んだ分析軸を確定し、関係抽出を開始する。"""
    session = store.load(session_id)
    if session is None:
        raise HTTPException(404, "セッションが見つかりません。")
    session.axis = req.axis
    if session.result is not None:
        session.result.axis = req.axis
    # ポーリングのレースを避けるため同期的に分析中へ遷移させる
    session.status = SessionStatus.ANALYZING
    session.progress_message = "関係抽出を開始しています..."
    store.save(session)

    background.add_task(tasks.analyze_session, session_id)
    return session


@app.get("/api/sessions/{session_id}/review")
async def get_review_list(session_id: str):
    """[推定]関係のみを検証状態付きで返す(検証リスト画面用)。"""
    session = store.load(session_id)
    if session is None:
        raise HTTPException(404, "セッションが見つかりません。")
    if session.result is None:
        return {"axis": session.axis, "items": []}

    items = []
    for r in session.result.inferred_relations():
        items.append({
            "relation": r.model_dump(),
            "status": session.status_of(r.id).value,
        })
    return {"axis": session.axis, "items": items}


@app.post("/api/sessions/{session_id}/relations/{relation_id}/verify")
async def verify_relation(session_id: str, relation_id: str, req: SetVerificationRequest):
    session = store.set_verification(session_id, relation_id, req.status)
    if session is None:
        raise HTTPException(404, "セッションが見つかりません。")
    return {"relation_id": relation_id, "status": req.status.value}


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    if not store.delete(session_id):
        raise HTTPException(404, "セッションが見つかりません。")
    return {"deleted": session_id}
