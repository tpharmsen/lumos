import type { Light, Scene } from "./api/client";

/** Approximate screen colour of white light; the same fit as the server uses. */
export function tempToHex(kelvin: number): string {
  const t = kelvin / 100;
  const red = t <= 66 ? 255 : 329.698727446 * (t - 60) ** -0.1332047592;
  const green = t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * (t - 60) ** -0.0755148492;
  const blue = t <= 66 ? 138.5177312231 * Math.log(t - 10) - 305.0447927307 : 255;
  return `#${[red, green, blue]
    .map((value) => Math.round(Math.max(0, Math.min(255, value))).toString(16).padStart(2, "0"))
    .join("")}`;
}

export function lightColor(light: { color?: string | null; temp?: number | null }): string {
  if (light.color) return light.color;
  return light.temp ? tempToHex(light.temp) : "#b9a9ff";
}

export function describe(light: Light | null | undefined, scenes: Scene[] = []): string {
  if (!light) return "Not responding";
  if (!light.on) return "Off";
  const brightness = light.brightness ? `${light.brightness}%` : "On";
  if (light.scene) return `${brightness} · ${scenes.find((s) => s.id === light.scene)?.name ?? "Scene"}`;
  if (light.temp) return `${brightness} · ${light.temp} K`;
  return brightness;
}
