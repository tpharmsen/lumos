import type { GradientSpec } from "./api/client";
import { lightColor } from "./light";

/** A CSS image showing the colours over the duration of one pass. */
export function gradientPreview(spec: GradientSpec): string {
  const total = spec.stops.slice(1).reduce((sum, stop) => sum + (stop.seconds ?? 0), 0);
  let passed = 0;
  const stops = spec.stops.map((stop, index) => {
    if (index > 0) passed += stop.seconds ?? 0;
    return `${lightColor(stop)} ${total ? ((passed / total) * 100).toFixed(1) : 0}%`;
  });
  return `linear-gradient(90deg, ${stops.join(", ")})`;
}

export function duration(seconds: number): string {
  const value = Math.max(0, Math.round(seconds));
  const h = Math.floor(value / 3600);
  const m = Math.floor((value % 3600) / 60);
  const s = value % 60;
  return [h && `${h} h`, m && `${m} min`, (s || !value) && `${s} s`].filter(Boolean).join(" ");
}
