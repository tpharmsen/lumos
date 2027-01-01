import { useState } from "react";
import type { GradientSpec, Stop } from "../api/client";
import { duration, gradientPreview } from "../gradient";
import { ColorField } from "./ColorField";

export const NEW_GRADIENT: GradientSpec = {
  name: "",
  stops: [
    { color: "#0030ff", temp: null, brightness: 80, seconds: 0 },
    { color: "#ff0000", temp: null, brightness: 80, seconds: 600 },
  ],
  loop: "none",
  ending: "hold",
  wave_seconds: 0,
  random_start: false,
};

function TimeFields({ seconds, onChange }: { seconds: number; onChange: (seconds: number) => void }) {
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return (
    <>
      <input
        type="number"
        aria-label="Minutes"
        min={0}
        max={1440}
        value={minutes}
        onChange={(e) => onChange(Number(e.target.value) * 60 + rest)}
      />
      min
      <input
        type="number"
        aria-label="Seconds"
        min={0}
        max={59}
        value={rest}
        onChange={(e) => onChange(minutes * 60 + Number(e.target.value))}
      />
      s
    </>
  );
}

const allEqual = (values: number[]) => values.every((value) => value === values[0]);

export function GradientEditor({
  initial,
  onSave,
  onCancel,
  saving,
}: {
  initial: GradientSpec;
  onSave: (spec: GradientSpec) => void;
  onCancel: () => void;
  saving: boolean;
}) {
  const [spec, setSpec] = useState(initial);
  // The step whose colour field is open.
  const [picking, setPicking] = useState<number | null>(null);
  // Rows need a stable identity while steps are added and removed.
  const [keys, setKeys] = useState(() => initial.stops.map((_, index) => index));
  const change = (values: Partial<GradientSpec>) => setSpec((old) => ({ ...old, ...values }));
  const changeStop = (index: number, values: Partial<Stop>) =>
    change({ stops: spec.stops.map((stop, i) => (i === index ? { ...stop, ...values } : stop)) });
  // Ticked to begin with if the gradient is already that uniform.
  const [oneBrightness, setOneBrightness] = useState(() => allEqual(initial.stops.map((stop) => stop.brightness ?? 100)));
  const [oneTime, setOneTime] = useState(() => allEqual(initial.stops.slice(1).map((stop) => stop.seconds ?? 0)));
  const brightness = spec.stops[0]?.brightness ?? 100;
  const time = spec.stops[1]?.seconds ?? 0;
  const setAll = (values: Partial<Stop>) => change({ stops: spec.stops.map((stop) => ({ ...stop, ...values })) });
  // The first step has no time of its own.
  const setTimes = (seconds: number) =>
    change({ stops: spec.stops.map((stop, i) => (i ? { ...stop, seconds } : stop)) });
  const total = spec.stops.slice(1).reduce((sum, stop) => sum + (stop.seconds ?? 0), 0);

  return (
    <form
      className="editor glass fields"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(spec);
      }}
    >
      <label>
        Name
        <input required maxLength={60} value={spec.name} onChange={(e) => change({ name: e.target.value })} />
      </label>
      <div className="preview" style={{ background: gradientPreview(spec) }} />
      <small>One pass takes {duration(total)}.</small>
      <label className="switch">
        <input
          type="checkbox"
          checked={oneBrightness}
          onChange={(e) => {
            setOneBrightness(e.target.checked);
            if (e.target.checked) setAll({ brightness });
          }}
        />
        Same brightness for all steps
      </label>
      {oneBrightness && (
        <label>
          Brightness of all steps {brightness}%
          <input
            type="range"
            min={10}
            max={100}
            value={brightness}
            onChange={(e) => setAll({ brightness: Number(e.target.value) })}
          />
        </label>
      )}
      <label className="switch">
        <input
          type="checkbox"
          checked={oneTime}
          onChange={(e) => {
            setOneTime(e.target.checked);
            if (e.target.checked) setTimes(time);
          }}
        />
        Same change time between all steps
      </label>
      {oneTime && (
        <div className="transition" role="group" aria-label="Change time of all steps">
          Change over
          <TimeFields seconds={time} onChange={setTimes} />
        </div>
      )}
      <ol>
        {spec.stops.map((stop, index) => (
          <li key={keys[index]}>
            {index > 0 && !oneTime && (
              <div className="transition" role="group" aria-label={`Time to change to step ${index + 1}`}>
                <span aria-hidden="true">↓</span>
                Change over
                <TimeFields seconds={stop.seconds ?? 0} onChange={(seconds) => changeStop(index, { seconds })} />
              </div>
            )}
            <div className="stop">
            <label>
              {index === 0 ? "Start with" : `Step ${index + 1}`}
              <select
                value={stop.temp ? "white" : "colour"}
                onChange={(e) =>
                  changeStop(
                    index,
                    e.target.value === "white" ? { temp: 2700, color: null } : { temp: null, color: "#8a00ff" },
                  )
                }
              >
                <option value="colour">Colour</option>
                <option value="white">White</option>
              </select>
            </label>
            {stop.temp ? (
              <label>
                {stop.temp} K
                <input
                  type="range"
                  className="warmth"
                  min={2200}
                  max={6500}
                  step={100}
                  value={stop.temp}
                  onChange={(e) => changeStop(index, { temp: Number(e.target.value) })}
                />
              </label>
            ) : (
              <label>
                Colour
                <button
                  type="button"
                  className="chip"
                  aria-label={`Colour of step ${index + 1}`}
                  aria-expanded={picking === keys[index]}
                  style={{ backgroundColor: stop.color ?? undefined }}
                  onClick={() => setPicking(picking === keys[index] ? null : (keys[index] ?? null))}
                />
              </label>
            )}
            {!oneBrightness && (
              <label>
                Brightness {stop.brightness}%
                <input
                  type="range"
                  min={10}
                  max={100}
                  value={stop.brightness}
                  onChange={(e) => changeStop(index, { brightness: Number(e.target.value) })}
                />
              </label>
            )}
            {spec.stops.length > 2 && (
              <button
                type="button"
                className="danger"
                aria-label={`Remove step ${index + 1}`}
                onClick={() => {
                  change({ stops: spec.stops.filter((_, i) => i !== index) });
                  setKeys(keys.filter((_, i) => i !== index));
                }}
              >
                Remove
              </button>
            )}
            {picking === keys[index] && stop.color && (
              <ColorField value={stop.color} onChange={(color) => changeStop(index, { color })} />
            )}
            </div>
          </li>
        ))}
      </ol>
      <div>
        <button
          type="button"
          disabled={spec.stops.length >= 30}
          onClick={() => {
            const last = spec.stops[spec.stops.length - 1];
            if (!last) return;
            change({ stops: [...spec.stops, { ...last, seconds: last.seconds || 600 }] });
            setKeys([...keys, Math.max(...keys) + 1]);
          }}
        >
          Add step
        </button>
      </div>
      <label>
        Repeat
        <select value={spec.loop} onChange={(e) => change({ loop: e.target.value as GradientSpec["loop"] })}>
          <option value="none">Play once</option>
          <option value="restart">Loop, starting over</option>
          <option value="pingpong">Loop, back and forth</option>
        </select>
      </label>
      <label>
        {spec.loop === "none" ? "When it finishes or is stopped" : "When it is stopped"}
        <select value={spec.ending} onChange={(e) => change({ ending: e.target.value as GradientSpec["ending"] })}>
          <option value="hold">Keep the last colour</option>
          <option value="off">Turn off</option>
          <option value="restore">Go back to how the lamps were</option>
        </select>
      </label>
      <label className="switch">
        <input
          type="checkbox"
          checked={spec.random_start}
          onChange={(e) => change({ random_start: e.target.checked })}
        />
        Each lamp starts at a random place
      </label>
      <label>
        Wave: seconds between one lamp and the next (0 changes them together)
        <input
          type="number"
          min={0}
          max={3600}
          disabled={spec.random_start}
          value={spec.wave_seconds}
          onChange={(e) => change({ wave_seconds: Number(e.target.value) })}
        />
      </label>
      <div className="actions">
        <button type="submit" className="primary" disabled={saving}>
          Save gradient
        </button>
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
