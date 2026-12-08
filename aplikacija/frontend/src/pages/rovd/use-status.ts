import { useCallback, useEffect, useState } from "react";
import { getStatus, startAnalysis, type Status } from "./api";

const POLL_MS = 2000;

/** Status analize sa servera. Dok analiza radi, osvjezava se svake 2 s. */
export function useStatus() {
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState(false);
  const [starting, setStarting] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setStatus(await getStatus());
      setError(false);
    } catch {
      setError(true);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const running = status?.running ?? false;
  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => void refresh(), POLL_MS);
    return () => clearInterval(id);
  }, [running, refresh]);

  const start = useCallback(async () => {
    setStarting(true);
    try {
      await startAnalysis();
      await refresh();
    } catch {
      setError(true);
    } finally {
      setStarting(false);
    }
  }, [refresh]);

  return { status, error, starting, start };
}
