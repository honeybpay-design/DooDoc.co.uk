import { useCallback, useEffect, useState } from "react";
import { pb } from "./pb";
import { useAuth } from "./auth";

// Loads every record the signed-in person owns from one place.
export function useRecords(name, sort = "-created") {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    setLoading(true);
    pb.collection(name)
      .getFullList({ sort, signal: controller.signal, requestKey: null })
      .then((list) => {
        setItems(list);
        setError("");
        setLoading(false);
      })
      .catch((e) => {
        if (controller.signal.aborted) return;
        if (e?.isAbort) return;
        setError("We couldn't load this just now. Please refresh and try again.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [name, sort, user, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { items, loading, error, reload };
}

export async function fileUrl(record, filename) {
  const token = await pb.files.getToken();
  return pb.files.getURL(record, filename, { token });
}
