import { useState } from "react";
import type { Light, LightChange } from "../api/client";
import { useThrottled } from "../hooks";

const SWATCHES = [
  ["Red", "#ff0000"],
  ["Orange", "#ff7a00"],
  ["Yellow", "#ffd000"],
  ["Green", "#00ff30"],
  ["Cyan", "#00e5ff"],
  ["Blue", "#0030ff"],
  ["Purple", "#8a00ff"],
  ["Pink", "#ff0090"],
] as const;

export function LightControls({ light, onChange }: { light?: Light | null; onChange: (change: LightChange) => void }) {
  const [brightness, setBrightness] = useState(light?.brightness ?? 100);
  const [color, setColor] = useState(light?.color ?? "#8a00ff");
  const [temp, setTemp] = useState(light?.temp ?? 2700);
  const [tab, setTab] = useState(light?.temp ? "white" : "colour");
  const send = useThrottled(onChange);

  const pickColor = (value: string) => {
    setColor(value);
    // Black is not a colour a lamp can show.
    if (value !== "#000000") send({ color: value });
  };

  return (
    <div className="controls">
      <div className="actions">
        <button type="button" className="primary" onClick={() => onChange({ on: true })}>
          On
        </button>
        <button type="button" onClick={() => onChange({ on: false })}>
          Off
        </button>
      </div>
      <label>
        Brightness {brightness}%
        <input
          type="range"
          min={10}
          max={100}
          value={brightness}
          onChange={(event) => {
            setBrightness(Number(event.target.value));
            send({ brightness: Number(event.target.value) });
          }}
        />
      </label>
      <div className="tabs">
        <button type="button" aria-pressed={tab === "colour"} onClick={() => setTab("colour")}>
          Colour
        </button>
        <button type="button" aria-pressed={tab === "white"} onClick={() => setTab("white")}>
          White
        </button>
      </div>
      {tab === "colour" ? (
        <div className="swatches">
          {SWATCHES.map(([name, value]) => (
            <button
              key={value}
              type="button"
              aria-label={name}
              style={{ backgroundColor: value }}
              onClick={() => pickColor(value)}
            />
          ))}
          <input type="color" aria-label="Custom colour" value={color} onChange={(e) => pickColor(e.target.value)} />
        </div>
      ) : (
        <label>
          White tone {temp} K
          <input
            type="range"
            className="warmth"
            min={2200}
            max={6500}
            step={100}
            value={temp}
            onChange={(event) => {
              setTemp(Number(event.target.value));
              send({ temp: Number(event.target.value) });
            }}
          />
        </label>
      )}
    </div>
  );
}
