import type { Stop } from "./api/client";

const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);

/** Slider positions in seconds, 1 second to 2 hours: fine at the short end, coarse at the long end. */
export const TOTAL_TIMES = [
  ...range(1, 10),
  ...[12, 15, 20, 25, 30, 40, 45, 50, 60, 75, 90, 105, 120, 150, 180],
  ...[4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 75, 80, 90, 100, 105, 110, 120].map(
    (minutes) => minutes * 60,
  ),
];

export function nearest(times: readonly number[], seconds: number): number {
  const distance = (index: number) => Math.abs((times[index] ?? 0) - seconds);
  return times.reduce((best, _, index) => (distance(index) < distance(best) ? index : best), 0);
}

/**
 * Stretch the changes to a total, in the proportions of `weights`. Each takes at
 * least a second, so a very short total can come out slightly longer.
 */
export function withTotal(stops: Stop[], weights: number[], total: number): Stop[] {
  const sum = weights.reduce((a, b) => a + b, 0);
  let before = 0;
  let end = 0;
  return stops.map((stop, index) => {
    if (!index) return stop;
    before += sum ? (weights[index - 1] ?? 0) : 1;
    const next = Math.max(end + 1, Math.round((before / (sum || weights.length)) * total));
    const seconds = next - end;
    end = next;
    return { ...stop, seconds };
  });
}
