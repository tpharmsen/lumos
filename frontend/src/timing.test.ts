import { expect, test } from "vitest";
import type { Stop } from "./api/client";
import { withTotal } from "./timing";

const stops: Stop[] = [0, 480, 600, 360, 360].map((seconds) => ({ color: "#ff0000", brightness: 50, seconds }));
const seconds = (result: Stop[]) => result.map((stop) => stop.seconds);

test("keeps the proportions and hits the total", () => {
  expect(seconds(withTotal(stops, [480, 600, 360, 360], 900))).toEqual([0, 240, 300, 180, 180]);
});

test("never makes a change instant", () => {
  expect(seconds(withTotal(stops, [480, 600, 360, 360], 1))).toEqual([0, 1, 1, 1, 1]);
});
