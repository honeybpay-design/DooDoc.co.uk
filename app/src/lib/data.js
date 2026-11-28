import { useCallback, useEffect, useState } from "react";
import { fileUrl as apiFileUrl, listRecords } from "./api";
import { useAuth } from "./auth";

export function useRecords(name, sort = "-created") {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(Boolean(user));
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!user) { setItems([]); setLoading(false); return undefined; }
    const controller = new AbortController();
    setLoading(true);
    listRecords(name, { signal: controller.signal }).then((list) => {
      const sorted = [...list].sort((a, b) => String(b.created || b.date || "").localeCompare(String(a.created || a.date || "")));
      setItems(sorted); setError(""); setLoading(false);
    }).catch((e) => {
      if (controller.signal.aborted) return;
      setError(e.status === 401 ? "Your session has expired. Please log in again." : "We couldn't load this just now. Please refresh and try again.");
      setLoading(false);
    });
    return () => controller.abort();
  }, [name, sort, user, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { items, loading, error, reload };
}

export function fileUrl(record) { return apiFileUrl(record); }
