/** Colours at full strength: hue in degrees and saturation from 0 (white) to 1. */
export interface HueSaturation {
  hue: number;
  saturation: number;
}

export function toHex({ hue, saturation }: HueSaturation): string {
  const channel = (n: number) => {
    const k = (n + hue / 60) % 6;
    const value = 1 - saturation * Math.max(0, Math.min(k, 4 - k, 1));
    return Math.round(value * 255)
      .toString(16)
      .padStart(2, "0");
  };
  return `#${channel(5)}${channel(3)}${channel(1)}`;
}

export function fromHex(color: string): HueSaturation {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
  const max = Math.max(r, g, b);
  const range = max - Math.min(r, g, b);
  if (!range) return { hue: 0, saturation: 0 };
  const sector = max === r ? (g - b) / range : max === g ? (b - r) / range + 2 : (r - g) / range + 4;
  return { hue: (sector * 60 + 360) % 360, saturation: range / max };
}
