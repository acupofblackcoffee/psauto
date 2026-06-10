import { useState } from "react";
import type { PaperMetadata } from "../types";

export function MetadataPanel({ items }: { items: PaperMetadata[] }) {
  const [open, setOpen] = useState(false);
  if (items.length === 0) return null;

  return (
    <section className="rounded-xl border border-slate-200 bg-white">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-5 py-3 text-left text-sm font-semibold text-slate-700"
      >
        論文メタデータ({items.length}本) — APA形式・アブスト・キーワード
        <span className="text-slate-400">{open ? "▲" : "▼"}</span>
      </button>
      {open && (
        <div className="divide-y divide-slate-100 border-t border-slate-100">
          {items.map((m) => (
            <div key={m.paper_id} className="px-5 py-4">
              <div className="text-sm font-medium text-slate-800">
                {m.title || m.paper_id}
                {m.year ? (
                  <span className="ml-2 text-slate-400">({m.year})</span>
                ) : null}
              </div>
              {m.apa && (
                <p className="mt-1 border-l-2 border-slate-200 pl-3 text-xs text-slate-500">
                  {m.apa}
                </p>
              )}
              {m.keywords.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {m.keywords.map((kw) => (
                    <span
                      key={kw}
                      className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600"
                    >
                      {kw}
                    </span>
                  ))}
                  {m.keywords_inferred && (
                    <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-700">
                      推定キーワード
                    </span>
                  )}
                </div>
              )}
              {m.abstract && (
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs text-indigo-600">
                    アブストラクトを表示
                  </summary>
                  <p className="mt-1 whitespace-pre-wrap text-xs leading-relaxed text-slate-600">
                    {m.abstract}
                  </p>
                </details>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
