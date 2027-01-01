import type { components } from "./schema";

type Schemas = components["schemas"];
export type Home = Schemas["HomeOut"];
export type Lamp = Schemas["LampOut"];
export type Room = Schemas["RoomOut"];
export type Light = Schemas["Light"];
export type LightChange = Partial<Schemas["Light"]>;
export type Target = Schemas["Target"];
export type Scene = Schemas["SceneOut"];
export type Preset = Schemas["PresetOut"];
export type GradientSpec = Schemas["GradientSpec"];
export type Gradient = Schemas["GradientOut"];
export type Stop = Schemas["Stop"];
export type Run = Schemas["RunOut"];
export type Schedules = Schemas["SchedulesOut"];
export type Schedule = Schemas["ScheduleOut"];
export type ScheduleSpec = Schemas["ScheduleSpec"];

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body) {
      if (typeof body.detail === "string") return body.detail;
      // Validation errors are a list.
      if (Array.isArray(body.detail)) {
        return body.detail.map((item: { msg?: string }) => item.msg?.replace("Value error, ", "")).join(". ");
      }
    }
  } catch {
    // Not JSON, for example an error page from a proxy.
  }
  return `Request failed (${response.status})`;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    ...(body !== undefined && {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  });
  if (!response.ok) throw new ApiError(response.status, await errorMessage(response));
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export const api = {
  session: () => request<Schemas["SessionStatus"]>("GET", "/auth/session"),
  login: (password: string) => request<Schemas["SessionStatus"]>("POST", "/auth/login", { password }),
  logout: () => request<Schemas["SessionStatus"]>("POST", "/auth/logout"),

  home: () => request<Home>("GET", "/lamps"),
  control: (target: Target, light: LightChange) =>
    request<Schemas["ControlOut"]>("POST", "/lamps/control", { target, light }),
  scan: () => request<Schemas["ScanOut"]>("POST", "/lamps/scan"),
  updateLamp: (mac: string, changes: Schemas["LampUpdate"]) => request<undefined>("PATCH", `/lamps/${mac}`, changes),
  moveLamp: (mac: string, step: -1 | 1) => request<undefined>("POST", `/lamps/${mac}/move`, { step }),
  identify: (mac: string) => request<undefined>("POST", `/lamps/${mac}/identify`),
  forgetLamp: (mac: string) => request<undefined>("DELETE", `/lamps/${mac}`),
  createRoom: (name: string) => request<undefined>("POST", "/rooms", { name }),
  renameRoom: (id: number, name: string) => request<undefined>("PATCH", `/rooms/${id}`, { name }),
  moveRoom: (id: number, step: -1 | 1) => request<undefined>("POST", `/rooms/${id}/move`, { step }),
  deleteRoom: (id: number) => request<undefined>("DELETE", `/rooms/${id}`),

  scenes: () => request<Scene[]>("GET", "/scenes"),
  presets: () => request<Preset[]>("GET", "/presets"),
  savePreset: (name: string, target: Target) => request<undefined>("POST", "/presets", { name, target }),
  applyPreset: (id: number) => request<Schemas["ControlOut"]>("POST", `/presets/${id}/apply`),
  deletePreset: (id: number) => request<undefined>("DELETE", `/presets/${id}`),

  gradients: () => request<Gradient[]>("GET", "/gradients"),
  saveGradient: (spec: GradientSpec, id?: number) =>
    request<undefined>(id ? "PUT" : "POST", id ? `/gradients/${id}` : "/gradients", spec),
  deleteGradient: (id: number) => request<undefined>("DELETE", `/gradients/${id}`),
  startGradient: (id: number, target: Target) => request<undefined>("POST", `/gradients/${id}/start`, { target }),
  runs: () => request<Run[]>("GET", "/gradients/runs"),
  stopRun: (id: number) => request<undefined>("DELETE", `/gradients/runs/${id}`),

  schedules: () => request<Schedules>("GET", "/schedules"),
  saveSchedule: (spec: ScheduleSpec, id?: number) =>
    request<undefined>(id ? "PUT" : "POST", id ? `/schedules/${id}` : "/schedules", spec),
  deleteSchedule: (id: number) => request<undefined>("DELETE", `/schedules/${id}`),
};
