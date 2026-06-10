"""セッションのファイルベース永続化層。

ディレクトリ構成:
  data/
    papers/{session_id}/      … アップロードされたPDFの保存先
    sessions/{session_id}.json … セッション状態(分析結果・検証状態を含む)

DBは使わず、JSONファイルで完結させる(ローカル個人ツールのため)。
"""
from __future__ import annotations

import datetime as _dt
import uuid
from pathlib import Path

from core.schemas import Session, SessionStatus, VerificationStatus

# プロジェクトルート直下の data/ をデータ領域とする
DATA_DIR = Path(__file__).parent.parent / "data"
PAPERS_DIR = DATA_DIR / "papers"
SESSIONS_DIR = DATA_DIR / "sessions"


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _ensure_dirs() -> None:
    PAPERS_DIR.mkdir(parents=True, exist_ok=True)
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def papers_dir(session_id: str) -> Path:
    d = PAPERS_DIR / session_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _session_path(session_id: str) -> Path:
    return SESSIONS_DIR / f"{session_id}.json"


def create_session(model: str) -> Session:
    _ensure_dirs()
    sid = uuid.uuid4().hex[:12]
    now = _now()
    session = Session(id=sid, status=SessionStatus.CREATED, created_at=now, updated_at=now, model=model)
    save(session)
    return session


def save(session: Session) -> None:
    _ensure_dirs()
    session.updated_at = _now()
    _session_path(session.id).write_text(session.model_dump_json(indent=2), encoding="utf-8")


def load(session_id: str) -> Session | None:
    path = _session_path(session_id)
    if not path.exists():
        return None
    return Session.model_validate_json(path.read_text(encoding="utf-8"))


def list_sessions() -> list[Session]:
    _ensure_dirs()
    sessions = []
    for path in SESSIONS_DIR.glob("*.json"):
        try:
            sessions.append(Session.model_validate_json(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    sessions.sort(key=lambda s: s.created_at, reverse=True)
    return sessions


def delete(session_id: str) -> bool:
    path = _session_path(session_id)
    existed = path.exists()
    if existed:
        path.unlink()
    # PDFも削除
    pdir = PAPERS_DIR / session_id
    if pdir.exists():
        for f in pdir.iterdir():
            f.unlink()
        pdir.rmdir()
    return existed


def set_verification(session_id: str, relation_id: str, status: VerificationStatus) -> Session | None:
    session = load(session_id)
    if session is None:
        return None
    if session.result is None:
        return session
    valid_ids = {r.id for r in session.result.relations}
    if relation_id not in valid_ids:
        return session
    session.verification[relation_id] = status
    save(session)
    return session
