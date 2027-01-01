# CLAUDE.md

Lumos controls Philips WiZ lamps from the browser. FastAPI/SQLite backend, React/Vite frontend, Docker Compose. It follows the conventions of `~/Documents/autotorrent`. Commands are in `README.md`.

## Architecture (`backend/src/lumos/`)

- `wiz.py` speaks the UDP protocol. Replies carry no request id, so there is one request per lamp at a time. Lamps are found by asking every address in `LUMOS_LAN_SUBNET`, because broadcasts do not leave the container.
- `lamps.py` keeps the registry (keyed by MAC, the address may change). `light.py` translates to WiZ parameters.
- `runner.py` runs gradients. Every change made by a person or schedule must go through `GradientRunner.apply`, so it takes the lamp out of its gradient.
- `gradient.py` is pure: the light at a given elapsed time. `scheduler.py` and `sun.py` handle schedules.

Run `npm run api-types` after changing a route or model; do not edit the generated files.
