import { useEffect, useState } from "react";

interface Action {
  error: Error | null;
  data?: unknown;
  submittedAt: number;
}

function message({ error, data }: Action): string | null {
  if (error) return error.message;
  if (data && typeof data === "object" && "failed" in data && Array.isArray(data.failed) && data.failed.length) {
    return `No answer from ${data.failed.join(", ")}`;
  }
  return null;
}

/** Shows what went wrong with the latest of these actions, for a few seconds. */
export function Notice({ actions }: { actions: Action[] }) {
  const latest = [...actions].sort((a, b) => b.submittedAt - a.submittedAt)[0];
  const text = latest ? message(latest) : null;
  const key = `${latest?.submittedAt}:${text}`;
  const [hidden, setHidden] = useState("");
  useEffect(() => {
    const timer = window.setTimeout(() => setHidden(key), 6000);
    return () => window.clearTimeout(timer);
  }, [key]);
  if (!text || hidden === key) return null;
  return (
    <p className="notice glass" role="alert">
      {text}
    </p>
  );
}
