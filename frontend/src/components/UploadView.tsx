import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { SessionSummary } from "../types";

export function UploadView({
  onOpenSession,
}: {
  onOpenSession: (id: string) => void;
}) {
  const [files, setFiles] = useState<File[]>([]);
  const [axis, setAxis] = useState("");
  const [model, setModel] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  const loadSessions = async () => {
    try {
      setSessions(await api.listSessions());
    } catch {
      /* ignore */
    }
  };

  useEffect(() => {
    loadSessions();
  }, []);

  const addFiles = (incoming: FileList | null) => {
    if (!incoming) return;
    const pdfs = Array.from(incoming).filter((f) =>
      f.name.toLowerCase().endsWith(".pdf"),
    );
    setFiles((prev) => {
      const names = new Set(prev.map((f) => f.name));
      return [...prev, ...pdfs.filter((f) => !names.has(f.name))];
    });
  };

  const submit = async () => {
    setError(null);
    if (files.length < 2) {
      setError("PDFは2本以上選択してください。");
      return;
    }
    setSubmitting(true);
    try {
      const { session_id } = await api.createSession(
        files,
        axis.trim() || undefined,
        model.trim() || undefined,
      );
      onOpenSession(session_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">
          新しい分析を始める
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          論文PDFを2〜10本アップロードします。アップロードしたファイルはローカルの
          <code className="mx-1 rounded bg-slate-100 px-1">data/papers/</code>
          に保存されます。
        </p>

        <div
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            addFiles(e.dataTransfer.files);
          }}
          className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center hover:border-indigo-400 hover:bg-indigo-50/40"
        >
          <span className="text-sm font-medium text-slate-700">
            クリック、またはドラッグ＆ドロップでPDFを追加
          </span>
          <span className="mt-1 text-xs text-slate-400">PDFのみ・2〜10本</span>
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf"
            multiple
            hidden
            onChange={(e) => addFiles(e.target.files)}
          />
        </div>

        {files.length > 0 && (
          <ul className="mt-4 space-y-1">
            {files.map((f) => (
              <li
                key={f.name}
                className="flex items-center justify-between rounded-md bg-slate-50 px-3 py-1.5 text-sm"
              >
                <span className="truncate text-slate-700">{f.name}</span>
                <button
                  onClick={() =>
                    setFiles((prev) => prev.filter((x) => x.name !== f.name))
                  }
                  className="ml-3 text-xs text-slate-400 hover:text-red-500"
                >
                  削除
                </button>
              </li>
            ))}
          </ul>
        )}

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <label className="block text-sm">
            <span className="text-slate-600">分析軸(任意)</span>
            <input
              value={axis}
              onChange={(e) => setAxis(e.target.value)}
              placeholder="例:時間軸の扱い(空欄なら候補を提案)"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-400 focus:outline-none"
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-600">モデル(任意)</span>
            <input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="例:openai/gpt-4o(空欄ならデフォルト)"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-400 focus:outline-none"
            />
          </label>
        </div>

        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

        <button
          onClick={submit}
          disabled={submitting}
          className="mt-5 rounded-md bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {submitting ? "アップロード中..." : "分析を開始"}
        </button>
      </section>

      {sessions.length > 0 && (
        <section>
          <h2 className="mb-3 text-sm font-semibold text-slate-700">
            過去のセッション
          </h2>
          <ul className="space-y-2">
            {sessions.map((s) => (
              <li
                key={s.id}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm"
              >
                <button
                  onClick={() => onOpenSession(s.id)}
                  className="flex-1 text-left"
                >
                  <div className="font-medium text-slate-800">
                    {s.axis || "(軸未設定)"}
                  </div>
                  <div className="mt-0.5 text-xs text-slate-400">
                    {s.created_at} ・ PDF {s.pdf_count}本 ・ 推定関係{" "}
                    {s.inferred_count}件
                  </div>
                </button>
                <span className="ml-4 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs text-slate-600">
                  {s.status}
                </span>
                <button
                  onClick={async () => {
                    await api.deleteSession(s.id);
                    loadSessions();
                  }}
                  className="ml-3 text-xs text-slate-400 hover:text-red-500"
                >
                  削除
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
