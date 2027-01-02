# Lumos

Self-hosted web control for Philips WiZ lamps, over your own network. No cloud account is needed.

- **Lamps:** on/off, brightness, colour and white tone, per lamp, room or all at once
- **Scenes:** the WiZ scenes and your own presets
- **Gradients:** slow colour changes in several steps, with looping and a wave across lamps
- **Schedules:** weekly, at a clock time or relative to sunrise or sunset

FastAPI and SQLite backend, React and Vite frontend, run with Docker Compose.

## Install

You need Linux with Docker Compose, and "Allow local communication" switched on in the WiZ app.

```bash
mkdir -p data && sudo chown 1000:1000 data
docker build -t lumos .
docker run --rm -it lumos python -m lumos hash-password
cp .env.example .env    # paste the two printed lines and fill in the rest
docker compose up -d
sudo tailscale serve --bg --https=5001 http://127.0.0.1:5001
```

`tailscale serve status` shows the HTTPS address. For access at home without Tailscale, set `LAN_ADDRESS` and `LUMOS_COOKIE_SECURE=false` in `.env`. That connection is plain HTTP, and the setting also drops the HTTPS-only flag from the cookie used over Tailscale.

To update: `git pull && docker compose up -d --build`. After changing `.env`, run `docker compose up -d`; `restart` does not apply it.

## Use

Six gradients come predefined: Coral, Coral reef, Northern lights and Forest loop slowly with a wave across the lamps; Sunrise and Sunset to bedtime take 30 minutes. Edit or delete them like your own.

If no lamps are found, check that `LUMOS_LAN_SUBNET` is your home network (`ip route` shows it). **Search for lamps** on the Setup page reports the range it searched.

Lamps are found automatically, and grouped like the rooms in the WiZ app. The names from the WiZ app are not available locally, so name lamps and rooms on the Setup page; **Blink** shows which lamp is which.

- A gradient can start each lamp with its own colour, spread evenly over it, which replaces the wave. The looping predefined ones do.
- Changing a lamp yourself (here, in the WiZ app or with its switch) takes it out of a running gradient.
- Gradients and schedules run on the server, so the browser can be closed. A running gradient continues after a restart.
- A schedule missed by more than two minutes, because the server was off, is skipped.
- Give the lamps fixed addresses in your router if you like; it is not required.

## Development

Needs [uv](https://docs.astral.sh/uv/) and Node 24 or newer.

```bash
cd backend && uv sync
uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run python -m lumos serve            # needs LUMOS_* variables, see config.py

cd frontend && npm ci
npm run dev                             # forwards /api to port 5001
npm test && npm run lint && npm run build
npm run api-types                       # after changing the API
```

The tests use fake lamps on 127.0.0.2 and up, so they need Linux. With `npm run dev`, set `LUMOS_PUBLIC_ORIGIN=http://localhost:5173` and `LUMOS_COOKIE_SECURE=false`.
