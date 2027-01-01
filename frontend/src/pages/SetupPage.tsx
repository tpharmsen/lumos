import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Lamp } from "../api/client";
import { Notice } from "../components/Notice";
import { ErrorMessage, Loading } from "../components/Status";
import { useAction, useHome } from "../hooks";

/** A name that is saved when the field is left or Enter is pressed. */
function NameField({ label, value, onSave }: { label: string; value: string; onSave: (name: string) => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        (document.activeElement as HTMLElement | null)?.blur();
      }}
    >
      <input
        aria-label={label}
        maxLength={60}
        value={draft ?? value}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => {
          const name = draft?.trim();
          if (name && name !== value) onSave(name);
          setDraft(null);
        }}
      />
    </form>
  );
}

export function SetupPage() {
  const queryClient = useQueryClient();
  const home = useHome();
  const [newRoom, setNewRoom] = useState("");

  const scan = useAction(api.scan, "home");
  const update = useAction((v: { mac: string; name?: string; room_id?: number | null }) => {
    const { mac, ...changes } = v;
    return api.updateLamp(mac, changes);
  }, "home");
  const move = useAction((v: { mac: string; step: -1 | 1 }) => api.moveLamp(v.mac, v.step), "home");
  const identify = useAction(api.identify);
  const forget = useAction(api.forgetLamp, "home");
  const createRoom = useAction(api.createRoom, "home");
  const renameRoom = useAction((v: { id: number; name: string }) => api.renameRoom(v.id, v.name), "home");
  const moveRoom = useAction((v: { id: number; step: -1 | 1 }) => api.moveRoom(v.id, v.step), "home");
  const deleteRoom = useAction(api.deleteRoom, "home");
  const logout = useMutation({
    mutationFn: api.logout,
    onSuccess: (session) => {
      queryClient.clear();
      queryClient.setQueryData(["session"], session);
    },
  });

  if (home.isPending) return <Loading />;
  if (!home.data) return <ErrorMessage error={home.error} />;
  const { rooms, lamps } = home.data;

  const card = (lamp: Lamp) => (
    <li key={lamp.mac} className="card glass">
      <NameField label={`Name of ${lamp.name}`} value={lamp.name} onSave={(name) => update.mutate({ mac: lamp.mac, name })} />
      <select
        aria-label={`Room of ${lamp.name}`}
        value={lamp.room_id ?? ""}
        onChange={(e) => update.mutate({ mac: lamp.mac, room_id: e.target.value ? Number(e.target.value) : null })}
      >
        <option value="">Without a room</option>
        {rooms.map((room) => (
          <option key={room.id} value={room.id}>
            {room.name}
          </option>
        ))}
      </select>
      <small>
        {lamp.light ? lamp.ip : `Not responding (last at ${lamp.ip})`} · {lamp.mac}
      </small>
      <div className="actions">
        <button type="button" disabled={!lamp.light} onClick={() => identify.mutate(lamp.mac)}>
          Blink
        </button>
        <button type="button" aria-label={`Move ${lamp.name} earlier`} onClick={() => move.mutate({ mac: lamp.mac, step: -1 })}>
          ↑
        </button>
        <button type="button" aria-label={`Move ${lamp.name} later`} onClick={() => move.mutate({ mac: lamp.mac, step: 1 })}>
          ↓
        </button>
        <button
          type="button"
          className="danger"
          onClick={() => window.confirm(`Forget ${lamp.name}? It returns if it is found again.`) && forget.mutate(lamp.mac)}
        >
          Forget
        </button>
      </div>
    </li>
  );

  return (
    <>
      <div className="section-head">
        <h1>Setup</h1>
        <div className="actions">
          <button type="button" className="primary" disabled={scan.isPending} onClick={() => scan.mutate(undefined)}>
            {scan.isPending ? "Searching…" : "Search for lamps"}
          </button>
          <button type="button" onClick={() => logout.mutate()} disabled={logout.isPending}>
            Sign out
          </button>
        </div>
      </div>
      {scan.data && (
        <p role="status">
          {scan.data.found} lamps answered in {scan.data.subnet}.
          {scan.data.found === 0 && " If that is not your home network, change LUMOS_LAN_SUBNET in .env."}
        </p>
      )}

      <section>
        <h2>Rooms</h2>
        <ul className="cards">
          {rooms.map((room) => (
            <li key={room.id} className="card glass">
              <NameField label={`Name of ${room.name}`} value={room.name} onSave={(name) => renameRoom.mutate({ id: room.id, name })} />
              <div className="actions">
                <button type="button" aria-label={`Move ${room.name} earlier`} onClick={() => moveRoom.mutate({ id: room.id, step: -1 })}>
                  ↑
                </button>
                <button type="button" aria-label={`Move ${room.name} later`} onClick={() => moveRoom.mutate({ id: room.id, step: 1 })}>
                  ↓
                </button>
                <button type="button" className="danger" onClick={() => deleteRoom.mutate(room.id)}>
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
          createRoom.mutate(newRoom, { onSuccess: () => setNewRoom("") });
        }}
      >
        <div className="narrow">
          <input aria-label="New room name" placeholder="New room" required maxLength={60} value={newRoom} onChange={(e) => setNewRoom(e.target.value)} />
        </div>
        <button type="submit">Add room</button>
      </form>

      <section>
        <h2>Lamps</h2>
        <p>
          <small>The order sets the direction in which a wave travels.</small>
        </p>
        <ul className="cards">{lamps.map(card)}</ul>
      </section>
      <Notice actions={[scan, update, move, identify, forget, createRoom, renameRoom, moveRoom, deleteRoom]} />
    </>
  );
}
