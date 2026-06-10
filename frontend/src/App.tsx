import { useState } from "react";
import { UploadView } from "./components/UploadView";
import { SessionFlow } from "./components/SessionFlow";

export default function App() {
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-4xl items-center justify-between px-6 py-4">
          <button
            onClick={() => setActiveSessionId(null)}
            className="text-lg font-semibold tracking-tight text-slate-900 hover:text-indigo-600"
          >
            PSAUTO
            <span className="ml-2 text-sm font-normal text-slate-400">
              文献マッピング
            </span>
          </button>
          {activeSessionId && (
            <button
              onClick={() => setActiveSessionId(null)}
              className="text-sm text-slate-500 hover:text-slate-800"
            >
              ← 一覧へ戻る
            </button>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-6 py-8">
        {activeSessionId ? (
          <SessionFlow
            sessionId={activeSessionId}
            onBack={() => setActiveSessionId(null)}
          />
        ) : (
          <UploadView onOpenSession={setActiveSessionId} />
        )}
      </main>
    </div>
  );
}
