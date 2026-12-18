"""THEaiBrain as an app in Home Assistant, for a house without a computer for AI.

The brain itself is light: it keeps the history, finds the habits and decides
when there is something worth suggesting. Only the question to the language
model is heavy, and that one goes to the AI agent the person already uses in
Home Assistant (ChatGPT, Gemini, Claude ...) through Home Assistant's AI task
(ai_task.generate_data). The GPU work is done in the cloud, not on Home
Assistant.

Recognising who is speaking stays in the app: no cloud agent can do that, and
a voice should not leave the house. The voice model is small and runs on the
processor; it can be turned off in the app's settings on a slow machine.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .suggest import SCHEMA

_LOGGER = logging.getLogger(__name__)
SUPERVISOR = "http://supervisor"
CORE_API = f"{SUPERVISOR}/core/api"
DISCOVERY_SERVICE = "thesmarthome"  # the integration's domain: Home Assistant offers the brain to it


def structure(schema: dict[str, Any] = SCHEMA) -> dict[str, Any]:
    """The suggestion's JSON schema as an AI task structure (fields with selectors)."""
    required = set(schema.get("required", []))
    fields: dict[str, Any] = {}
    for name, spec in schema["properties"].items():
        kind = spec.get("type")
        if kind == "boolean":
            selector: dict[str, Any] = {"boolean": {}}
        elif kind == "array":
            selector = {"text": {"multiple": True}}
        else:
            selector = {"text": {}}
        fields[name] = {"description": name, "required": name in required, "selector": selector}
    return fields


def ai_task_request(system: str, user: str, entity_id: str | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "task_name": "THEaiBrain suggestion",
        "instructions": f"{system}\n\n{user}",
        "structure": structure(),
    }
    if entity_id:
        data["entity_id"] = entity_id
    return data


def parse_ai_task(body: Any) -> dict[str, Any]:
    """The answer of POST /api/services/ai_task/generate_data?return_response."""
    response = body.get("service_response") if isinstance(body, dict) else None
    data = response.get("data") if isinstance(response, dict) else None
    if not isinstance(data, dict):
        return {}
    ids = data.get("entity_id")
    if isinstance(ids, str):
        data["entity_id"] = [part.strip() for part in ids.split(",") if part.strip()]
    elif ids is None:
        data["entity_id"] = []
    return data


def ai_task(api: str, token: str, entity_id: str | None = None) -> Callable[[str, str], Awaitable[dict]]:
    """Ask Home Assistant's AI task, that is the person's cloud agent, for a suggestion."""

    async def ask(system: str, user: str) -> dict:
        async with ClientSession(timeout=ClientTimeout(total=120)) as session:
            async with session.post(
                f"{api.rstrip('/')}/services/ai_task/generate_data?return_response",
                json=ai_task_request(system, user, entity_id),
                headers={"Authorization": f"Bearer {token}"},
            ) as response:
                if response.status >= 400:
                    text = await response.text()
                    # Most often: no AI task entity is set up, or none is preferred.
                    raise RuntimeError(f"Home Assistant's AI task answered {response.status}: {text[:300]}")
                return parse_ai_task(await response.json())

    return ask


def log_address(address: str, token: str) -> None:
    """The address and the token in the app's log, to enter them by hand if THEsmartHome did not find the brain."""
    _LOGGER.info(
        "To connect by hand: THEsmartHome → Configure → Assistant. Address: %s  Token: %s", address, token
    )


async def announce(token: str, port: int, supervisor_token: str, attempts: int = 10) -> bool:
    """Tell Home Assistant where the brain is, so THEsmartHome finds it by itself."""
    headers = {"Authorization": f"Bearer {supervisor_token}"}
    for attempt in range(attempts):
        try:
            async with ClientSession(timeout=ClientTimeout(total=15), headers=headers) as session:
                async with session.get(f"{SUPERVISOR}/addons/self/info") as response:
                    response.raise_for_status()
                    host = (await response.json())["data"]["hostname"]
                config = {"host": host, "port": port, "token": token}
                async with session.post(
                    f"{SUPERVISOR}/discovery", json={"service": DISCOVERY_SERVICE, "config": config}
                ) as response:
                    response.raise_for_status()
            _LOGGER.info("THEsmartHome can now find the brain at http://%s:%s", host, port)
            log_address(f"http://{host}:{port}", token)
            return True
        except (ClientError, KeyError, TimeoutError) as err:
            _LOGGER.warning("Could not tell Home Assistant where the brain is (%s), trying again", err)
            await asyncio.sleep(min(60, 5 * (attempt + 1)))
    # Home Assistant could not be told: the address it can usually reach the app on.
    log_address(f"http://<this app's hostname>:{port}", token)
    return False
