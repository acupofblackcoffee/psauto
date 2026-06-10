import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { ReviewItem, Session, VerificationStatus } from "../types";
import { MetadataPanel } from "./MetadataPanel";

type Filter = "未検証" | "確認済み" | "棄却" | "すべて";

const RELATION_BADGE: Record<string, string> = {
  応答: "bg-blue-100 text-blue-700",
  前提共有: "bg-purple-100 text-purple-700",
  用語不一致: "bg-orange-100 text-orange-700",
};

export function ReviewView({ session }: { session: Session }) {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [filter, setFilter] = useState<Filter>("未検証");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getReviewList(session.id).then((r) => {
      setItems(r.items);
      setLoading(false);
    });
  }, [session.id]);

  const counts = useMemo(() => {
    const c = { 未検証: 0, 確認済み: 0, 棄却: 0 };
    items.forEach((it) => (c[it.status] += 1));
    return c;
  }, [items]);

  const explicitCount = session.result
    ? session.result.relations.filter((r) => r.evidence_tag === "明示").length
    : 0;

  const setStatus = async (
    relationId: string,
    status: VerificationStatus,
  ) => {
    // 楽観的更新
    setItems((prev) =>
      prev.map((it) =>
        it.relation.id === relationId ? { ...it, status } : it,
      ),
    );
    try {
      await api.verifyRelation(session.id, relationId, status);
    } catch {
      // 失敗時は再取得で整合を回復
      const r = await api.getReviewList(session.id);
      setItems(r.items);
    }
  };

  const visible = items.filter(
    (it) => filter === "すべて" || it.status === filter,
  );

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">検証リスト</h2>
        <p className="mt-1 text-sm text-slate-500">
          分析軸:<span className="font-medium text-slate-700">{session.axis}</span>
        </p>
        <p className="mt-2 text-sm text-slate-500">
          幻覚対策として、<strong>[推定]</strong>
          で抽出された関係を1件ずつ確認します。棄却した関係はグラフ(Phase 3)から除外され、
          エクスポート(Phase 4)にも含まれません。
          <span className="ml-1 text-slate-400">
            ([明示]関係 {explicitCount} 件は原文引用付きのため検証不要)
          </span>
        </p>
      </section>

      <MetadataPanel items={session.result?.paper_metadata ?? []} />

      <div className="flex flex-wrap gap-2">
        {(["未検証", "確認済み", "棄却", "すべて"] as Filter[]).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-full px-3.5 py-1.5 text-sm ${
              filter === f
                ? "bg-indigo-600 text-white"
                : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
            }`}
          >
            {f}
            {f !== "すべて" && (
              <span className="ml-1.5 opacity-70">{counts[f]}</span>
            )}
          </button>
        ))}
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">読み込み中...</p>
      ) : visible.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-300 bg-white py-10 text-center text-sm text-slate-400">
          {filter === "未検証"
            ? "未検証の関係はありません。すべて確認済みです。"
            : "該当する関係はありません。"}
        </p>
      ) : (
        <ul className="space-y-3">
          {visible.map((it) => {
            const r = it.relation;
            return (
              <li
                key={r.id}
                className="rounded-xl border border-slate-200 bg-white p-5"
              >
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-medium text-slate-800">
                    {r.source_paper_id}
                  </span>
                  <span className="text-slate-400">→</span>
                  <span className="font-medium text-slate-800">
                    {r.target_paper_id}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs ${
                      RELATION_BADGE[r.relation_type] ?? "bg-slate-100"
                    }`}
                  >
                    {r.relation_type}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500">
                    [推定]
                  </span>
                  <StatusPill status={it.status} />
                </div>

                <p className="mt-3 text-sm text-slate-700">{r.description}</p>

                {r.reasoning && (
                  <div className="mt-2 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-800">
                    <span className="font-semibold">推論過程:</span>{" "}
                    {r.reasoning}
                  </div>
                )}

                {r.term_mismatch && (
                  <div className="mt-2 text-xs text-slate-500">
                    用語対応:『{r.term_mismatch.term_in_source}』 ↔ 『
                    {r.term_mismatch.term_in_target}』(
                    {r.term_mismatch.pattern})
                  </div>
                )}

                <div className="mt-4 flex gap-2">
                  <button
                    onClick={() => setStatus(r.id, "確認済み")}
                    className={`rounded-md px-4 py-1.5 text-sm font-medium ${
                      it.status === "確認済み"
                        ? "bg-emerald-600 text-white"
                        : "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                    }`}
                  >
                    ✓ 確認済み
                  </button>
                  <button
                    onClick={() => setStatus(r.id, "棄却")}
                    className={`rounded-md px-4 py-1.5 text-sm font-medium ${
                      it.status === "棄却"
                        ? "bg-red-600 text-white"
                        : "bg-red-50 text-red-700 hover:bg-red-100"
                    }`}
                  >
                    ✗ 棄却
                  </button>
                  {it.status !== "未検証" && (
                    <button
                      onClick={() => setStatus(r.id, "未検証")}
                      className="rounded-md px-3 py-1.5 text-sm text-slate-400 hover:text-slate-700"
                    >
                      取り消し
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function StatusPill({ status }: { status: VerificationStatus }) {
  if (status === "確認済み")
    return (
      <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs text-emerald-700">
        確認済み
      </span>
    );
  if (status === "棄却")
    return (
      <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs text-red-700">
        棄却
      </span>
    );
  return null;
}
