"""バックグラウンドで実行する分析タスク。

進捗は逐次セッションへ保存し、UIはポーリングで取得する
(ローカルツールのためWebSocketは使わずポーリングで十分)。

2段階構成:
  prepare_session  … メタデータ抽出 + 分析軸の候補提示(ユーザーの軸選択待ちへ)
  analyze_session  … 引用フィルタ + 関係抽出(検証リスト生成)
"""
from __future__ import annotations

from pathlib import Path

from core.pipeline import (
    load_papers,
    run_extraction,
    run_metadata,
    suggest_axis_candidates,
)
from core.schemas import AnalysisOutput, SessionStatus

from . import store


def _set_progress(session_id: str, message: str) -> None:
    session = store.load(session_id)
    if session is None:
        return
    session.progress_message = message
    store.save(session)


async def prepare_session(session_id: str) -> None:
    """メタデータ抽出と分析軸候補の生成。完了後は軸選択待ちにする。

    ただしユーザーがアップロード時に軸を明示済みの場合は、
    そのまま関係抽出まで進める。
    """
    session = store.load(session_id)
    if session is None:
        return

    try:
        session.status = SessionStatus.ANALYZING
        store.save(session)

        pdf_paths = [store.papers_dir(session_id) / fn for fn in session.pdf_filenames]
        papers = load_papers(pdf_paths)

        def cb(msg: str) -> None:
            _set_progress(session_id, msg)

        # メタデータ抽出
        metadata_list = await run_metadata(papers, model=session.model, progress_cb=cb)

        # 結果オブジェクトにメタデータを先行保存(relationsは後で埋める)
        session = store.load(session_id)
        session.result = AnalysisOutput(axis=session.axis or "", papers=[], paper_metadata=metadata_list, relations=[])

        # 軸が未指定なら候補を提示して軸選択待ちへ
        if not session.axis:
            candidates = await suggest_axis_candidates(papers, metadata_list, model=session.model, progress_cb=cb)
            session.axis_candidates = candidates
            session.status = SessionStatus.AWAITING_AXIS
            session.progress_message = "分析軸を選択してください。"
            store.save(session)
            return

        store.save(session)
        # 軸が決まっているなら続けて関係抽出
        await analyze_session(session_id)

    except Exception as e:  # noqa: BLE001
        session = store.load(session_id)
        if session is not None:
            session.status = SessionStatus.FAILED
            session.error_message = str(e)
            store.save(session)


async def analyze_session(session_id: str) -> None:
    """確定した分析軸で引用フィルタ + 関係抽出を実行する。"""
    session = store.load(session_id)
    if session is None or not session.axis:
        return

    try:
        session.status = SessionStatus.ANALYZING
        store.save(session)

        pdf_paths = [store.papers_dir(session_id) / fn for fn in session.pdf_filenames]
        papers = load_papers(pdf_paths)

        metadata_list = session.result.paper_metadata if session.result else []

        def cb(msg: str) -> None:
            _set_progress(session_id, msg)

        result = await run_extraction(
            papers,
            session.axis,
            metadata_list,
            model=session.model,
            progress_cb=cb,
        )

        session = store.load(session_id)
        session.result = result
        session.status = SessionStatus.DONE
        session.progress_message = "分析完了。検証リストを確認してください。"
        store.save(session)

    except Exception as e:  # noqa: BLE001
        session = store.load(session_id)
        if session is not None:
            session.status = SessionStatus.FAILED
            session.error_message = str(e)
            store.save(session)
