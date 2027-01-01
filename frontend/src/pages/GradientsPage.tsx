import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type GradientSpec, type Target } from "../api/client";
import { GradientEditor, NEW_GRADIENT } from "../components/GradientEditor";
import { Notice } from "../components/Notice";
import { ErrorMessage, Loading } from "../components/Status";
import { ALL, TargetSelect, targetName } from "../components/TargetSelect";
import { duration, gradientPreview } from "../gradient";
import { useAction, useHome } from "../hooks";

export function GradientsPage() {
  const home = useHome();
  const gradients = useQuery({ queryKey: ["gradients"], queryFn: api.gradients });
  const runs = useQuery({ queryKey: ["runs"], queryFn: api.runs, refetchInterval: 2000, staleTime: 0 });
  const [target, setTarget] = useState<Target>(ALL);
  const [editing, setEditing] = useState<{ id?: number; spec: GradientSpec } | null>(null);

  const save = useAction((value: { id?: number; spec: GradientSpec }) => api.saveGradient(value.spec, value.id), "gradients");
  const remove = useAction(api.deleteGradient, "gradients");
  const start = useAction((id: number) => api.startGradient(id, target), "runs", "home");
  const stop = useAction(api.stopRun, "runs", "home");

  if (editing) {
    return (
      <>
        <h1>{editing.id ? "Edit gradient" : "New gradient"}</h1>
        <section>
          <GradientEditor
            initial={editing.spec}
            saving={save.isPending}
            onCancel={() => setEditing(null)}
            onSave={(spec) => save.mutate({ id: editing.id, spec }, { onSuccess: () => setEditing(null) })}
          />
        </section>
        <Notice actions={[save]} />
      </>
    );
  }

  return (
    <>
      <div className="section-head">
        <h1>Gradients</h1>
        <button type="button" className="primary" onClick={() => setEditing({ spec: NEW_GRADIENT })}>
          New gradient
        </button>
      </div>

      {!!runs.data?.length && (
        <section>
          <h2>Running now</h2>
          <ul className="cards">
            {runs.data.map((run) => (
              <li key={run.id} className="card glass">
                <strong>{run.name}</strong>
                <small>{run.lamps.map((mac) => targetName({ type: "lamp", id: mac }, home.data)).join(", ")}</small>
                {run.looping ? (
                  <small>Looping for {duration(run.elapsed_seconds)}</small>
                ) : (
                  <>
                    <div className="progress">
                      <div style={{ width: `${Math.min(100, (run.elapsed_seconds / run.length_seconds) * 100)}%` }} />
                    </div>
                    <small>{duration(run.length_seconds - run.elapsed_seconds)} left</small>
                  </>
                )}
                <div className="actions">
                  <button type="button" onClick={() => stop.mutate(run.id)}>
                    Stop
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <div className="narrow">
          <TargetSelect home={home.data} value={target} onChange={setTarget} label="Start on" />
        </div>
      </section>
      <section>
        {gradients.isPending && <Loading />}
        {gradients.isError && <ErrorMessage error={gradients.error} />}
        {gradients.data?.length === 0 && <p className="empty">No gradients yet.</p>}
        <ul className="cards">
          {gradients.data?.map(({ id, spec }) => (
            <li key={id} className="card glass">
              <strong>{spec.name}</strong>
              <div className="preview" style={{ background: gradientPreview(spec) }} />
              <small>
                {duration(spec.stops.slice(1).reduce((sum, s) => sum + (s.seconds ?? 0), 0))}
                {spec.loop !== "none" && " · loops"}
                {spec.random_start ? " · random start" : !!spec.wave_seconds && " · wave"}
              </small>
              <div className="actions">
                <button type="button" className="primary" aria-label={`Start ${spec.name}`} onClick={() => start.mutate(id)}>
                  Start
                </button>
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
      <Notice actions={[start, stop, remove]} />
    </>
  );
}
