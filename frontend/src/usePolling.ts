import { useEffect, useRef, useState } from "react";

/**
 * intervalMs ごとに fetcher を呼び、結果を返す。
 * shouldStop が true を返したらポーリングを止める(完了/失敗時など)。
 */
export function usePolling<T>(
  fetcher: () => Promise<T>,
  intervalMs: number,
  shouldStop: (value: T) => boolean,
  deps: unknown[] = [],
) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stopped = useRef(false);

  useEffect(() => {
    stopped.current = false;
    let timer: ReturnType<typeof setTimeout>;

    const tick = async () => {
      try {
        const value = await fetcher();
        if (stopped.current) return;
        setData(value);
        setError(null);
        if (shouldStop(value)) return;
      } catch (e) {
        if (stopped.current) return;
        setError(e instanceof Error ? e.message : String(e));
      }
      timer = setTimeout(tick, intervalMs);
    };

    tick();
    return () => {
      stopped.current = true;
      clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, error };
}
