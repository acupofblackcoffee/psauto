import { useState } from "react";
import { api } from "../api";
import { usePolling } from "../usePolling";
import type { Session } from "../types";
import { AxisSelect } from "./AxisSelect";
import { ReviewView } from "./ReviewView";

export function SessionFlow({
  sessionId,
  onBack,
}: {
  sessionId: string;
  onBack: () => void;
}) {
  // 軸選択後にポーリングを再開するためのキー
  const [pollKey, setPollKey] = useState(0);

  // 完了/失敗/軸選択待ち になったらポーリング停止
  const { data: session, error } = usePolling<Session>(
    () => api.getSession(sessionId),
    1500,
    (s) =>
      s.status === "完了" ||
      s.status === "失敗" ||
      s.status === "軸選択待ち",
    [sessionId, pollKey],
  );

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        読み込みエラー: {error}
      </div>
    );
  }

  if (!session) {
    return <Spinner label="読み込み中..." />;
  }

  switch (session.status) {
    case "失敗":
      return (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          分析に失敗しました: {session.error_message}
        </div>
      );

    case "軸選択待ち":
      return (
        <AxisSelect
          session={session}
          onBack={onBack}
          onAxisSet={() => setPollKey((k) => k + 1)}
        />
      );

    case "完了":
      return <ReviewView session={session} />;

    default:
      // 作成済み / 分析中
      return (
        <Spinner
          label={session.progress_message || "処理を開始しています..."}
        />
      );
  }
}

function Spinner({ label }: { label: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white py-16">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-200 border-t-indigo-600" />
      <p className="mt-4 text-sm text-slate-600">{label}</p>
    </div>
  );
}
