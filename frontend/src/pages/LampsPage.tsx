import { useState, type CSSProperties } from "react";
import { api, type Lamp, type LightChange, type Target } from "../api/client";
import { Icon } from "../components/Icon";
import { LightControls } from "../components/LightControls";
import { Notice } from "../components/Notice";
import { Sheet } from "../components/Sheet";
import { ErrorMessage, Loading } from "../components/Status";
import { ALL, targetName } from "../components/TargetSelect";
import { useAction, useHome, useScenes } from "../hooks";
import { describe, lightColor } from "../light";

export function LampsPage() {
  const home = useHome();
  const scenes = useScenes();
  const [open, setOpen] = useState<Target | null>(null);
  const control = useAction(
    ({ target, light }: { target: Target; light: LightChange }) => api.control(target, light),
    "home",
    "runs",
  );
  const apply = (target: Target, light: LightChange) => control.mutate({ target, light });

  if (home.isPending) return <Loading label="Looking for lamps" />;
  if (!home.data) return <ErrorMessage error={home.error} onRetry={() => void home.refetch()} />;
  const { rooms, lamps } = home.data;

  const groups: { target: Target | null; name: string; lamps: Lamp[] }[] = [
    ...rooms.map((room) => ({
      target: { type: "room" as const, id: String(room.id) },
      name: room.name,
      lamps: lamps.filter((lamp) => lamp.room_id === room.id),
    })),
    { target: null, name: "Without a room", lamps: lamps.filter((lamp) => lamp.room_id === null) },
  ].filter((group) => group.lamps.length > 0);

  const buttons = (target: Target, name: string) => (
    <div className="actions">
      <button type="button" aria-label={`Turn on ${name}`} onClick={() => apply(target, { on: true })}>
        On
      </button>
      <button type="button" aria-label={`Turn off ${name}`} onClick={() => apply(target, { on: false })}>
        Off
      </button>
      <button type="button" aria-label={`Adjust ${name}`} onClick={() => setOpen(target)}>
        <Icon name="setup" />
        Adjust
      </button>
    </div>
  );
  const selected =
    open?.type === "lamp" ? lamps.find((lamp) => lamp.mac === open.id) : lamps.find((lamp) => lamp.light?.on);

  return (
    <>
      <div className="section-head">
        <h1>Lamps</h1>
        {lamps.length > 0 && buttons(ALL, "all lamps")}
      </div>
      {lamps.length === 0 && <p className="empty">No lamps found yet. Search again on the Setup page.</p>}
      {groups.map((group) => (
        <section key={group.name + (group.target?.id ?? "")}>
          <div className="section-head">
            <h2>{group.name}</h2>
            {group.target && buttons(group.target, group.name)}
          </div>
          <ul className="lamps">
            {group.lamps.map((lamp) => (
              <li key={lamp.mac} className="lamp glass">
                <button
                  type="button"
                  className="bulb"
                  aria-label={`Power ${lamp.name}`}
                  aria-pressed={lamp.light?.on ?? false}
                  disabled={!lamp.light}
                  style={{ "--light": lightColor(lamp.light ?? {}) } as CSSProperties}
                  onClick={() => apply({ type: "lamp", id: lamp.mac }, { on: !lamp.light?.on })}
                >
                  <Icon name="power" />
                </button>
                <button
                  type="button"
                  className="open"
                  disabled={!lamp.light}
                  onClick={() => setOpen({ type: "lamp", id: lamp.mac })}
                >
                  <span>
                    <strong>{lamp.name}</strong>
                    <small>{describe(lamp.light, scenes.data)}</small>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {open && (
        <Sheet title={targetName(open, home.data)} onClose={() => setOpen(null)}>
          <LightControls light={selected?.light} onChange={(light) => apply(open, light)} />
        </Sheet>
      )}
      <Notice actions={[control]} />
    </>
  );
}
