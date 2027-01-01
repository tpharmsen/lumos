import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { api } from "./api/client";

export const useHome = () => useQuery({ queryKey: ["home"], queryFn: api.home, refetchInterval: 3000, staleTime: 0 });

export const useScenes = () => useQuery({ queryKey: ["scenes"], queryFn: api.scenes, staleTime: Infinity });

/** A change on the server; afterwards the named queries are loaded again. */
export function useAction<V, R>(action: (value: V) => Promise<R>, ...keys: string[]) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: action,
    onSettled: () => Promise.all(keys.map((key) => queryClient.invalidateQueries({ queryKey: [key] }))),
  });
}

/** Passes on at most one value per interval, and always the last one. */
export function useThrottled<T>(send: (value: T) => void, interval = 250): (value: T) => void {
  const latest = useRef(send);
  const state = useRef<{ timer?: number; value?: { current: T } }>({});
  useEffect(() => {
    latest.current = send;
  });
  return (value: T) => {
    const pending = state.current;
    if (pending.timer !== undefined) {
      pending.value = { current: value };
      return;
    }
    latest.current(value);
    const next = () => {
      const queued = pending.value;
      pending.value = undefined;
      pending.timer = undefined;
      if (queued) {
        latest.current(queued.current);
        pending.timer = window.setTimeout(next, interval);
      }
    };
    pending.timer = window.setTimeout(next, interval);
  };
}
