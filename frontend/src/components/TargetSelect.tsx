import type { Home, Target } from "../api/client";

export const ALL: Target = { type: "all" };

const encode = (target: Target) => (target.type === "all" ? "all" : `${target.type}:${target.id}`);

function decode(value: string): Target {
  const [type, id] = value.split(":");
  return type === "room" || type === "lamp" ? { type, id } : ALL;
}

export function targetName(target: Target, home: Home | undefined): string {
  if (target.type === "all") return "All lamps";
  const found =
    target.type === "room"
      ? home?.rooms.find((room) => String(room.id) === target.id)
      : home?.lamps.find((lamp) => lamp.mac === target.id);
  return found?.name ?? "Unknown";
}

export function TargetSelect({
  home,
  value,
  onChange,
  label = "Lamps",
}: {
  home: Home | undefined;
  value: Target;
  onChange: (target: Target) => void;
  label?: string;
}) {
  return (
    <label>
      {label}
      <select value={encode(value)} onChange={(event) => onChange(decode(event.target.value))}>
        <option value="all">All lamps</option>
        <optgroup label="Rooms">
          {home?.rooms.map((room) => (
            <option key={room.id} value={`room:${room.id}`}>
              {room.name}
            </option>
          ))}
        </optgroup>
        <optgroup label="Single lamps">
          {home?.lamps.map((lamp) => (
            <option key={lamp.mac} value={`lamp:${lamp.mac}`}>
              {lamp.name}
            </option>
          ))}
        </optgroup>
      </select>
    </label>
  );
}
