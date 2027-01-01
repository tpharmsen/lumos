import { useState, type KeyboardEvent, type PointerEvent } from "react";
import { fromHex, toHex, type HueSaturation } from "../color";

const STEPS: Record<string, [number, number]> = {
  ArrowLeft: [-10, 0],
  ArrowRight: [10, 0],
  ArrowUp: [0, -0.1],
  ArrowDown: [0, 0.1],
};
const clamp = (value: number, max: number) => Math.max(0, Math.min(max, value));

/** Hues from left to right, from white at the top to full colour at the bottom. */
export function ColorField({ value, onChange }: { value: string; onChange: (color: string) => void }) {
  const { hue, saturation } = fromHex(value);
  // What is being typed, until it is a complete colour or the field is left.
  const [draft, setDraft] = useState<string | null>(null);

  const type = (text: string) => {
    setDraft(text);
    const digits = /^#?([0-9a-f]{6})$/i.exec(text.trim())?.[1]?.toLowerCase();
    // Black is not a colour a lamp can show.
    if (digits && digits !== "000000") onChange(`#${digits}`);
  };

  const pick = (next: HueSaturation) => onChange(toHex(next));
  const point = (event: PointerEvent<HTMLButtonElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    if (!box.width || !box.height) return;
    pick({
      // 360 would wrap round to the left edge.
      hue: clamp(((event.clientX - box.left) / box.width) * 360, 359),
      saturation: clamp((event.clientY - box.top) / box.height, 1),
    });
  };
  const step = (event: KeyboardEvent) => {
    const move = STEPS[event.key];
    if (!move) return;
    const next = { hue: clamp(hue + move[0], 359), saturation: clamp(saturation + move[1], 1) };
    // At an edge the key is left alone, so a TV remote can move on.
    if (toHex(next) === toHex({ hue, saturation })) return;
    event.preventDefault();
    pick(next);
  };

  return (
    <div className="color-picker">
    <button
      type="button"
      className="color-field"
      aria-label={`Colour field, now ${value}`}
      onKeyDown={step}
      onPointerDown={(event) => {
        event.currentTarget.setPointerCapture?.(event.pointerId);
        point(event);
      }}
      onPointerMove={(event) => event.buttons && point(event)}
    >
      <span style={{ left: `${(hue / 360) * 100}%`, top: `${saturation * 100}%`, background: value }} />
    </button>
    <label>
      Hex
      <input
        type="text"
        maxLength={7}
        spellCheck={false}
        autoCapitalize="off"
        autoComplete="off"
        value={draft ?? value}
        onChange={(event) => type(event.target.value)}
        onBlur={() => setDraft(null)}
        // Enter finishes the field rather than saving a surrounding form.
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          setDraft(null);
        }}
      />
    </label>
    </div>
  );
}
