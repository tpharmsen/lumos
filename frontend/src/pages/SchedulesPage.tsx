import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Home, type ScheduleSpec } from "../api/client";
import { Notice } from "../components/Notice";
import { ErrorMessage, Loading } from "../components/Status";
import { ALL, TargetSelect, targetName } from "../components/TargetSelect";
import { useAction, useHome, useScenes } from "../hooks";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const NEW_SCHEDULE: ScheduleSpec = {
  name: "",
  enabled: true,
  days: [0, 1, 2, 3, 4, 5, 6],
  trigger: "time",
  time: "07:00",
  offset_minutes: 0,
  action: { type: "on", preset_id: null, gradient_id: null, scene: null, brightness: null },
  target: ALL,
};

function when(spec: ScheduleSpec): string {
  const days = spec.days.length === 7 ? "Every day" : [...spec.days].sort().map((day) => DAYS[day]).join(", ");
  if (spec.trigger === "time") return `${days} at ${spec.time}`;
  const offset = spec.offset_minutes ?? 0;
  const shift = offset ? `${Math.abs(offset)} min ${offset < 0 ? "before" : "after"} ` : "at ";
  return `${days} ${shift}${spec.trigger}`;
}

export function SchedulesPage() {
  const home = useHome();
  const scenes = useScenes();
  const presets = useQuery({ queryKey: ["presets"], queryFn: api.presets });
  const gradients = useQuery({ queryKey: ["gradients"], queryFn: api.gradients });
  const schedules = useQuery({ queryKey: ["schedules"], queryFn: api.schedules, staleTime: 0 });
  const [editing, setEditing] = useState<{ id?: number; spec: ScheduleSpec } | null>(null);

  const save = useAction((value: { id?: number; spec: ScheduleSpec }) => api.saveSchedule(value.spec, value.id), "schedules");
  const remove = useAction(api.deleteSchedule, "schedules");

  function what(spec: ScheduleSpec, data: Home | undefined): string {
    const { action } = spec;
    if (action.type === "preset") {
      return `Preset ${presets.data?.find((p) => p.id === action.preset_id)?.name ?? ""}`;
    }
    const name =
      action.type === "scene"
        ? scenes.data?.find((s) => s.id === action.scene)?.name
        : action.type === "gradient"
          ? gradients.data?.find((g) => g.id === action.gradient_id)?.spec.name
          : action.type === "on"
            ? "Turn on"
            : "Turn off";
    return `${name ?? ""} · ${targetName(spec.target, data)}`;
  }

  if (editing) {
    const { spec } = editing;
    const change = (values: Partial<ScheduleSpec>) => setEditing({ ...editing, spec: { ...spec, ...values } });
    const changeAction = (values: Partial<ScheduleSpec["action"]>) => change({ action: { ...spec.action, ...values } });
    const choose = (type: ScheduleSpec["action"]["type"]) =>
      change({
        action: {
          type,
          brightness: null,
          preset_id: type === "preset" ? (presets.data?.[0]?.id ?? null) : null,
          gradient_id: type === "gradient" ? (gradients.data?.[0]?.id ?? null) : null,
          scene: type === "scene" ? 6 : null,
        },
      });
    return (
      <>
        <h1>{editing.id ? "Edit schedule" : "New schedule"}</h1>
        <form
          className="editor glass fields"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate(editing, { onSuccess: () => setEditing(null) });
          }}
        >
          <label>
            Name
            <input required maxLength={60} value={spec.name} onChange={(e) => change({ name: e.target.value })} />
          </label>
          <div className="days" role="group" aria-label="Days">
            {DAYS.map((label, day) => (
              <button
                key={label}
                type="button"
                aria-pressed={spec.days.includes(day)}
                onClick={() =>
                  change({ days: spec.days.includes(day) ? spec.days.filter((d) => d !== day) : [...spec.days, day] })
                }
              >
                {label}
              </button>
            ))}
          </div>
          <label>
            Moment
            <select value={spec.trigger} onChange={(e) => change({ trigger: e.target.value as ScheduleSpec["trigger"] })}>
              <option value="time">Clock time</option>
              <option value="sunrise" disabled={!schedules.data?.sun_available}>
                Sunrise
              </option>
              <option value="sunset" disabled={!schedules.data?.sun_available}>
                Sunset
              </option>
            </select>
          </label>
          {!schedules.data?.sun_available && (
            <small>Sunrise and sunset need LUMOS_LATITUDE and LUMOS_LONGITUDE in .env.</small>
          )}
          {spec.trigger === "time" ? (
            <label>
              Time
              <input type="time" required value={spec.time ?? ""} onChange={(e) => change({ time: e.target.value })} />
            </label>
          ) : (
            <label>
              Minutes after {spec.trigger} (negative is before)
              <input
                type="number"
                min={-720}
                max={720}
                value={spec.offset_minutes}
                onChange={(e) => change({ offset_minutes: Number(e.target.value) })}
              />
            </label>
          )}
          <label>
            Do
            <select value={spec.action.type} onChange={(e) => choose(e.target.value as ScheduleSpec["action"]["type"])}>
              <option value="on">Turn on</option>
              <option value="off">Turn off</option>
              <option value="preset" disabled={!presets.data?.length}>
                Apply a preset
              </option>
              <option value="scene">Start a WiZ scene</option>
              <option value="gradient" disabled={!gradients.data?.length}>
                Start a gradient
              </option>
            </select>
          </label>
          {spec.action.type === "preset" && (
            <label>
              Preset
              <select value={spec.action.preset_id ?? ""} onChange={(e) => changeAction({ preset_id: Number(e.target.value) })}>
                {presets.data?.map((preset) => (
                  <option key={preset.id} value={preset.id}>
                    {preset.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {spec.action.type === "gradient" && (
            <label>
              Gradient
              <select
                value={spec.action.gradient_id ?? ""}
                onChange={(e) => changeAction({ gradient_id: Number(e.target.value) })}
              >
                {gradients.data?.map((gradient) => (
                  <option key={gradient.id} value={gradient.id}>
                    {gradient.spec.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {spec.action.type === "scene" && (
            <label>
              Scene
              <select value={spec.action.scene ?? ""} onChange={(e) => changeAction({ scene: Number(e.target.value) })}>
                {scenes.data?.map((scene) => (
                  <option key={scene.id} value={scene.id}>
                    {scene.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {(spec.action.type === "on" || spec.action.type === "scene") && (
            <label>
              Brightness % (empty keeps it as it was)
              <input
                type="number"
                min={10}
                max={100}
                value={spec.action.brightness ?? ""}
                onChange={(e) => changeAction({ brightness: e.target.value ? Number(e.target.value) : null })}
              />
            </label>
          )}
          {spec.action.type !== "preset" && (
            <TargetSelect home={home.data} value={spec.target} onChange={(target) => change({ target })} />
          )}
          <div className="actions">
            <button type="submit" className="primary" disabled={save.isPending || spec.days.length === 0}>
              Save schedule
            </button>
            <button type="button" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </form>
        <Notice actions={[save]} />
      </>
    );
  }

  return (
    <>
      <div className="section-head">
        <h1>Schedules</h1>
        <button type="button" className="primary" onClick={() => setEditing({ spec: NEW_SCHEDULE })}>
          New schedule
        </button>
      </div>
      <section>
        {schedules.isPending && <Loading />}
        {schedules.isError && <ErrorMessage error={schedules.error} />}
        {schedules.data?.items.length === 0 && <p className="empty">No schedules yet.</p>}
        <ul className="cards">
          {schedules.data?.items.map(({ id, spec, next_run }) => (
            <li key={id} className="card glass">
              <strong>{spec.name}</strong>
              <span>{when(spec)}</span>
              <small>{what(spec, home.data)}</small>
              <small>
                {next_run
                  ? `Next: ${new Date(next_run).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" })}`
                  : "Not planned"}
              </small>
              <label className="switch">
                <input
                  type="checkbox"
                  checked={spec.enabled}
                  onChange={(e) => save.mutate({ id, spec: { ...spec, enabled: e.target.checked } })}
                />
                Enabled
              </label>
              <div className="actions">
                <button type="button" onClick={() => setEditing({ id, spec })}>
                  Edit
                </button>
                <button
                  type="button"
                  className="danger"
                  onClick={() => window.confirm(`Delete ${spec.name}?`) && remove.mutate(id)}
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      </section>
      <Notice actions={[save, remove]} />
    </>
  );
}
