"""The WiZ local protocol: JSON over UDP, port 38899."""

import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from lumos.errors import LampError

logger = logging.getLogger(__name__)

Params = dict[str, Any]


class _Protocol(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.waiting: dict[tuple[str, str], asyncio.Future[Params]] = {}

    def datagram_received(self, data: bytes, addr: tuple[str | Any, int]) -> None:
        if message := _parse(data):
            future = self.waiting.get((addr[0], message["method"]))
            if future and not future.done():
                future.set_result(message)

    def error_received(self, exc: Exception) -> None:
        # ICMP errors from addresses without a lamp.
        logger.debug("UDP error: %s", exc)


class _ScanProtocol(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.found: dict[str, Params] = {}

    def datagram_received(self, data: bytes, addr: tuple[str | Any, int]) -> None:
        message = _parse(data)
        if message and message["method"] == "getSystemConfig":
            if isinstance(result := message.get("result"), dict):
                self.found[addr[0]] = result

    def error_received(self, exc: Exception) -> None:
        logger.debug("UDP error: %s", exc)


def _parse(data: bytes) -> Params | None:
    try:
        message = json.loads(data)
    except ValueError:
        return None
    if isinstance(message, dict) and isinstance(message.get("method"), str):
        return message
    return None


def _datagram(method: str, params: Params) -> bytes:
    return json.dumps({"method": method, "params": params}).encode()


async def _open[P: asyncio.DatagramProtocol](protocol: P) -> asyncio.DatagramTransport:
    transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
        lambda: protocol,
        local_addr=("0.0.0.0", 0),  # noqa: S104 - replies only
    )
    return transport


class WizClient:
    def __init__(self, port: int = 38899, timeout: float = 0.7, attempts: int = 3) -> None:
        self._port = port
        self._timeout = timeout
        self._attempts = attempts
        # Replies carry no request id, so each lamp gets one request at a time.
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._transport: asyncio.DatagramTransport | None = None
        self._protocol = _Protocol()

    async def open(self) -> None:
        self._transport = await _open(self._protocol)

    def close(self) -> None:
        if self._transport:
            self._transport.close()

    def _send(self, host: str, method: str, params: Params) -> None:
        if not self._transport:
            raise RuntimeError("WizClient is not open")
        self._transport.sendto(_datagram(method, params), (host, self._port))

    async def request(self, host: str, method: str, params: Params | None = None) -> Params:
        async with self._locks[host]:
            future: asyncio.Future[Params] = asyncio.get_running_loop().create_future()
            self._protocol.waiting[host, method] = future
            try:
                for _ in range(self._attempts):
                    self._send(host, method, params or {})
                    done, _pending = await asyncio.wait([future], timeout=self._timeout)
                    if done:
                        break
                else:
                    raise LampError(f"The lamp at {host} did not answer")
            finally:
                del self._protocol.waiting[host, method]
        reply = future.result()
        result = reply.get("result")
        if not isinstance(result, dict) or result.get("success") is False:
            raise LampError(f"The lamp at {host} refused {method}: {reply.get('error', reply)}")
        return result

    async def get_pilot(self, host: str) -> Params:
        return await self.request(host, "getPilot")

    async def set_pilot(self, host: str, params: Params) -> None:
        await self.request(host, "setPilot", params)

    async def scan(
        self, hosts: Iterable[str], wait: float = 1.5, rounds: int = 2
    ) -> dict[str, Params]:
        """Ask every address for its configuration; broadcasts do not leave a container.

        This uses its own socket: packets for unused addresses sit in the send buffer for
        seconds while the system looks for them, which would hold back commands.
        """
        targets = list(hosts)
        protocol = _ScanProtocol()
        transport = await _open(protocol)
        try:
            for _ in range(rounds):
                for index, host in enumerate(targets):
                    if host not in protocol.found:
                        data = _datagram("getSystemConfig", {})
                        transport.sendto(data, (host, self._port))
                    if index % 32 == 31:
                        await asyncio.sleep(0.05)
                while transport.get_write_buffer_size():  # type: ignore[attr-defined]  # noqa: ASYNC110
                    await asyncio.sleep(0.1)
                await asyncio.sleep(wait)
        finally:
            transport.close()
        return protocol.found
