import { expect, test } from "vitest";
import { fromHex, toHex } from "./color";

test("converts both ways", () => {
  for (const color of ["#ff0000", "#00ff00", "#0000ff", "#ff8000", "#ffffff", "#ff80c0"]) {
    expect(toHex(fromHex(color))).toBe(color);
  }
});

test("a dark colour keeps its hue at full strength", () => {
  expect(toHex(fromHex("#c06000"))).toBe("#ff8000");
});
