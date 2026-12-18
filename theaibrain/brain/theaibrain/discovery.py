"""THEaiBrain on a computer tells the network where it is, so THEsmartHome finds it.

The brain announces _theaibrain._tcp on the local network (mDNS, like
printers and speakers do). Home Assistant sees it and THEsmartHome asks once
whether to use it. When the person says yes, THEsmartHome fetches the token
with POST /pair.

The token is never announced. /pair hands it out only once, and only during
the first hour after the brain starts, until a Home Assistant has taken it.
Running the installer again opens it again (python -m theaibrain --open-pairing),
for example after a new Home Assistant.
"""

from __future__ import annotations

import logging
import socket
import time
import uuid

import ifaddr
from zeroconf import IPVersion
from zeroconf.asyncio import AsyncServiceInfo, AsyncZeroconf

from .store import Store

_LOGGER = logging.getLogger(__name__)
SERVICE = "_theaibrain._tcp.local."
PAIR_WINDOW = 60 * 60  # seconds after the start that /pair is open, if no Home Assistant has paired
PAIRED = "paired_at"


class Pairing:
    """Hands the token to the first Home Assistant that asks, within the window."""

    def __init__(self, store: Store, token: str, opened: float | None = None) -> None:
        self.store = store
        self.token = token
        self.opened = time.time() if opened is None else opened
        self.paired = bool(store.get(PAIRED))

    def is_open(self, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        return not self.paired and now - self.opened < PAIR_WINDOW

    def close(self, now: float | None = None) -> None:
        """A Home Assistant has the token (it took it, or it already uses it): no one else gets it."""
        if not self.paired:
            self.paired = True
            self.store.set(PAIRED, time.time() if now is None else now)
            _LOGGER.info("A Home Assistant has the token: pairing is closed")

    def take(self, now: float | None = None) -> str | None:
        if not self.is_open(now):
            return None
        self.close(now)
        return self.token


def open_pairing(store: Store) -> None:
    store.set(PAIRED, None)


def addresses() -> list[str]:
    """This computer's IPv4 addresses on the local network."""
    found = []
    for adapter in ifaddr.get_adapters():
        for ip in adapter.ips:
            if isinstance(ip.ip, str) and not ip.ip.startswith(("127.", "169.254.")):
                found.append(ip.ip)
    return sorted(set(found))


def service_info(port: int, version: str, host: str | None = None, ips: list[str] | None = None) -> AsyncServiceInfo:
    host = (host or socket.gethostname()).split(".")[0] or "theaibrain"
    return AsyncServiceInfo(
        SERVICE,
        f"THEaiBrain {host}.{SERVICE}",
        addresses=[socket.inet_aton(ip) for ip in (ips if ips is not None else addresses())],
        port=port,
        properties={"version": version, "id": f"{uuid.getnode():012x}"},
        server=f"{host}.local.",
    )


async def advertise(port: int, version: str) -> AsyncZeroconf | None:
    """Start announcing the brain. Returns what to close at the end, or None if it could not."""
    try:
        zc = AsyncZeroconf(ip_version=IPVersion.V4Only)
        await zc.async_register_service(service_info(port, version), allow_name_change=True)
    except Exception as err:  # noqa: BLE001 - the brain works without it; it is then entered by hand
        _LOGGER.warning("Could not announce the brain on the network (%s); enter it in THEsmartHome by hand", err)
        return None
    _LOGGER.info("Announced on the network as %s", SERVICE)
    return zc
