"""WiZ lamps on loopback addresses, speaking the same UDP protocol."""

import json
import socket
import threading
from typing import Any

START = {"state": True, "sceneId": 0, "temp": 2700, "dimming": 50}


class FakeLamp:
    def __init__(self, ip: str, port: int, mac: str, room: int) -> None:
        self.ip, self.mac, self.room = ip, mac, room
        self.pilot: dict[str, Any] = dict(START)
        self.commands: list[dict[str, Any]] = []
        # An unplugged lamp stays silent.
        self.online = True
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.bind((ip, port))
        self._socket.settimeout(0.05)
        self._closed = False
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._closed:
            try:
                data, address = self._socket.recvfrom(4096)
            except TimeoutError:
                continue
            if not self.online:
                continue
            message = json.loads(data)
            method, params = message["method"], message.get("params", {})
            if method == "setPilot":
                self.commands.append(params)
                self._set(params)
                result: dict[str, Any] = {"success": True}
            elif method == "getPilot":
                result = {"mac": self.mac, **self.pilot}
            else:
                result = {"mac": self.mac, "roomId": self.room, "moduleName": "ESP_SHRGB_01"}
            self._socket.sendto(json.dumps({"method": method, "result": result}).encode(), address)

    def _set(self, params: dict[str, Any]) -> None:
        # Like real lamps, a new mode replaces the old one.
        if {"r", "temp", "sceneId"} & params.keys():
            for key in ("r", "g", "b", "c", "w", "temp"):
                self.pilot.pop(key, None)
            self.pilot["sceneId"] = 0
        self.pilot.update(params)

    def close(self) -> None:
        self._closed = True
        self._thread.join()
        self._socket.close()
