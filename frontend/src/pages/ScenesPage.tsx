import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Target } from "../api/client";
import { Notice } from "../components/Notice";
import { ErrorMessage, Loading } from "../components/Status";
import { ALL, TargetSelect, targetName } from "../components/TargetSelect";
import { useAction, useHome, useScenes, useThrottled } from "../hooks";

export function ScenesPage() {
  const home = useHome();
  const scenes = useScenes();
  const presets = useQuery({ queryKey: ["presets"], queryFn: api.presets });
  const [target, setTarget] = useState<Target>(ALL);
  const [name, setName] = useState("");
  const [speed, setSpeed] = useState(100);

  const save = useAction((presetName: string) => api.savePreset(presetName, target), "presets");
  const apply = useAction(api.applyPreset, "home", "runs");
  const remove = useAction(api.deletePreset, "presets");
  const control = useAction(
    (light: { scene?: number; speed?: number }) => api.control(target, light),
    "home",
    "runs",
  );
  const sendSpeed = useThrottled((value: number) => control.mutate({ speed: value }));

  return (
    <>
      <h1>Scenes</h1>
      <div className="narrow">
        <TargetSelect home={home.data} value={target} onChange={setTarget} />
      </div>

      <section>
        <h2>Your presets</h2>
        {presets.isPending && <Loading />}
        {presets.isError && <ErrorMessage error={presets.error} />}
        {presets.data?.length === 0 && <p className="empty">Set your lamps as you like them, then save that here.</p>}
        <ul className="cards">
          {presets.data?.map((preset) => (
            <li key={preset.id} className="card glass">
              <strong>{preset.name}</strong>
              <small>
                {Object.keys(preset.lights)
                  .map((mac) => targetName({ type: "lamp", id: mac }, home.data))
                  .join(", ")}
              </small>
              <div className="actions">
                <button type="button" className="primary" onClick={() => apply.mutate(preset.id)}>
                  Apply
                </button>
                <button
                  type="button"
                  className="danger"
                  aria-label={`Delete ${preset.name}`}
                  onClick={() => window.confirm(`Delete ${preset.name}?`) && remove.mutate(preset.id)}
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <form
        className="actions"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(name, { onSuccess: () => setName("") });
        }}
      >
        <div className="narrow">
          <input
            aria-label="Preset name"
            placeholder="Name for the current state"
            required
            maxLength={60}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <button type="submit" className="primary" disabled={save.isPending}>
          Save preset of {targetName(target, home.data)}
        </button>
      </form>

      <section>
        <h2>WiZ scenes</h2>
        <label className="narrow">
          Speed of moving effects {speed}%
          <input
            type="range"
            min={10}
            max={200}
            value={speed}
            onChange={(event) => {
              setSpeed(Number(event.target.value));
              sendSpeed(Number(event.target.value));
            }}
          />
        </label>
        <div className="scenes">
          {scenes.data?.map((scene) => (
            <button
              key={scene.id}
              type="button"
              onClick={() => control.mutate({ scene: scene.id, ...(scene.has_speed && { speed }) })}
            >
              {scene.name}
            </button>
          ))}
        </div>
      </section>
      <Notice actions={[save, apply, remove, control]} />
    </>
  );
}
