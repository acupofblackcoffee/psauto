import { useState } from "react";
import { api } from "../api";
import type { Session } from "../types";
import { MetadataPanel } from "./MetadataPanel";

export function AxisSelect({
  session,
  onBack,
  onAxisSet,
}: {
  session: Session;
  onBack: () => void;
  onAxisSet: () => void;
}) {
  const [manual, setManual] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const choose = async (axis: string) => {
    if (!axis.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.setAxis(session.id, axis.trim());
      onAxisSet();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <MetadataPanel items={session.result?.paper_metadata ?? []} />

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">
          分析軸を選択してください
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          文献間の関係を比較する視点を選びます。システムは軸を自動決定しません。
          キーワードと重複した候補は、より深い視点の代替軸に差し替えています。
        </p>

        <div className="mt-4 space-y-2">
          {session.axis_candidates.map((c) => (
            <button
              key={c.axis}
              disabled={submitting}
              onClick={() => choose(c.axis)}
              className="block w-full rounded-lg border border-slate-200 px-4 py-3 text-left hover:border-indigo-400 hover:bg-indigo-50/40 disabled:opacity-50"
            >
              <div className="flex items-center gap-2 text-sm font-medium text-slate-800">
                {c.axis}
                {c.overlaps_keyword && (
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs text-emerald-700">
                    代替軸
                  </span>
                )}
              </div>
              <div className="mt-0.5 text-xs text-slate-500">{c.rationale}</div>
            </button>
          ))}
        </div>

        <div className="mt-4 flex gap-2">
          <input
            value={manual}
            onChange={(e) => setManual(e.target.value)}
            placeholder="または分析軸を自分で入力"
            className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-400 focus:outline-none"
            onKeyDown={(e) => e.key === "Enter" && choose(manual)}
          />
          <button
            disabled={submitting || !manual.trim()}
            onClick={() => choose(manual)}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            この軸で分析
          </button>
        </div>

        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

        <button
          onClick={onBack}
          className="mt-4 text-sm text-slate-400 hover:text-slate-700"
        >
          ← 一覧へ戻る
        </button>
      </section>
    </div>
  );
}
