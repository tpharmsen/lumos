import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Gradient, Home } from "./api/client";
import { App } from "./App";

const home: Home = {
  rooms: [{ id: 1, name: "Study" }],
  lamps: [
    { mac: "aaaaaaaaaaa1", name: "Desk", room_id: 1, ip: "10.0.0.2", model: "m", light: { on: true, temp: 2700, brightness: 40 } },
    { mac: "aaaaaaaaaaa2", name: "Shelf", room_id: 1, ip: "10.0.0.3", model: "m", light: null },
  ],
};
const gradient: Gradient = {
  id: 7,
  spec: {
    name: "Dawn",
    stops: [
      { color: "#0000ff", brightness: 50, seconds: 0 },
      { color: "#ff0000", brightness: 50, seconds: 90 },
    ],
    loop: "none",
    ending: "hold",
    wave_seconds: 0,
    random_start: false,
  },
};

let routes: Record<string, unknown>;
const calls: { key: string; body: unknown }[] = [];

beforeEach(() => {
  calls.length = 0;
  vi.stubGlobal("scrollTo", vi.fn(() => Promise.resolve()));
  routes = {
    "GET /api/auth/session": { authenticated: true },
    "GET /api/lamps": home,
    "GET /api/scenes": [{ id: 4, name: "Party", has_speed: true }],
    "GET /api/presets": [],
    "GET /api/gradients": [gradient],
    "GET /api/gradients/runs": [],
    "POST /api/gradients/7/start": {},
    "POST /api/lamps/control": { failed: [] },
    "GET /api/schedules": { items: [], sun_available: false },
    "POST /api/schedules": {},
  };
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url}`;
    calls.push({ key, body: typeof init?.body === "string" ? JSON.parse(init.body) : undefined });
    const body = routes[key];
    return body === undefined ? Response.json({ detail: `No route ${key}` }, { status: 404 }) : Response.json(body);
  }));
});
afterEach(cleanup);

function open(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const sent = (key: string) => calls.find((call) => call.key === key)?.body;

test("signs in and shows the lamps", async () => {
  routes["GET /api/auth/session"] = { authenticated: false };
  routes["POST /api/auth/login"] = { authenticated: true };
  open("/");
  await userEvent.type(await screen.findByLabelText("Password"), "secret{Enter}");
  await screen.findByRole("heading", { name: "Study" });
  expect(screen.getByText("Not responding")).toBeTruthy();
});

test("switches a lamp and a room", async () => {
  open("/");
  await userEvent.click(await screen.findByRole("button", { name: "Power Desk" }));
  expect(sent("POST /api/lamps/control")).toEqual({ target: { type: "lamp", id: "aaaaaaaaaaa1" }, light: { on: false } });
  calls.length = 0;
  await userEvent.click(screen.getByRole("button", { name: "Turn off Study" }));
  expect(sent("POST /api/lamps/control")).toEqual({ target: { type: "room", id: "1" }, light: { on: false } });
});

test("starts a gradient on a room", async () => {
  open("/gradients");
  await screen.findByText("1 min 30 s");
  await userEvent.selectOptions(screen.getByLabelText("Start on"), "room:1");
  await userEvent.click(screen.getByRole("button", { name: "Start Dawn" }));
  expect(sent("POST /api/gradients/7/start")).toEqual({ target: { type: "room", id: "1" } });
});

test("says where it searched when no lamp is found", async () => {
  routes["POST /api/lamps/scan"] = { found: 0, subnet: "192.168.1.0/24" };
  open("/setup");
  await userEvent.click(await screen.findByRole("button", { name: "Search for lamps" }));
  expect((await screen.findByRole("status")).textContent).toContain("0 lamps answered in 192.168.1.0/24. If that");
});

test("picks a gradient colour and a random start", async () => {
  routes["PUT /api/gradients/7"] = {};
  open("/gradients");
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  await userEvent.click(screen.getByRole("button", { name: "Colour of step 1" }));
  screen.getByRole("button", { name: /^Colour field/ }).focus();
  await userEvent.keyboard("{ArrowRight}");
  await userEvent.click(screen.getByLabelText("Each lamp starts at a random place"));
  await userEvent.click(screen.getByRole("button", { name: "Save gradient" }));
  expect(sent("PUT /api/gradients/7")).toMatchObject({
    random_start: true,
    stops: [{ color: "#2b00ff" }, { color: "#ff0000" }],
  });
});

test("types a hex colour and a time between two steps", async () => {
  routes["PUT /api/gradients/7"] = {};
  open("/gradients");
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  await userEvent.click(screen.getByRole("button", { name: "Colour of step 1" }));
  const hex = screen.getByLabelText("Hex");
  await userEvent.clear(hex);
  // Enter must not save the form.
  await userEvent.type(hex, "00FF80{Enter}");
  expect(sent("PUT /api/gradients/7")).toBeUndefined();
  await userEvent.click(screen.getByLabelText("Same change time between all steps"));
  const minutes = within(screen.getByRole("group", { name: "Time to change to step 2" })).getByLabelText("Minutes");
  await userEvent.type(minutes, "{Backspace}5");
  await userEvent.click(screen.getByRole("button", { name: "Save gradient" }));
  expect(sent("PUT /api/gradients/7")).toMatchObject({ stops: [{ color: "#00ff80" }, { seconds: 330 }] });
});

test("sets brightness and change time for all steps at once", async () => {
  routes["PUT /api/gradients/7"] = {};
  open("/gradients");
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  await userEvent.click(screen.getByRole("button", { name: "Add step" }));
  expect(screen.queryByRole("group", { name: "Time to change to step 2" })).toBeNull();
  fireEvent.change(screen.getByLabelText(/Brightness of all steps/), { target: { value: "30" } });
  const shared = within(screen.getByRole("group", { name: "Change time of all steps" }));
  await userEvent.type(shared.getByLabelText("Minutes"), "{Backspace}2");
  await userEvent.click(screen.getByRole("button", { name: "Save gradient" }));
  expect(sent("PUT /api/gradients/7")).toMatchObject({
    stops: [
      { brightness: 30, seconds: 0 },
      { brightness: 30, seconds: 150 },
      { brightness: 30, seconds: 150 },
    ],
  });
});

test("creates a schedule without a location", async () => {
  open("/schedules");
  await userEvent.click(await screen.findByRole("button", { name: "New schedule" }));
  expect(screen.getByRole<HTMLOptionElement>("option", { name: "Sunset" }).disabled).toBe(true);
  await userEvent.type(screen.getByLabelText("Name"), "Morning");
  await userEvent.click(screen.getByRole("button", { name: "Sun" }));
  await userEvent.click(screen.getByRole("button", { name: "Save schedule" }));
  expect(sent("POST /api/schedules")).toMatchObject({ name: "Morning", days: [0, 1, 2, 3, 4, 5], time: "07:00" });
});
