"""The cloud timer that notices the home machine's bot has stopped (Azure Functions, Python).

Deployed by `scripts/deploy-watch.sh`, which copies `src/abogi/watch.py` here as
`watch.py` (the decision lives there and is tested with the rest of Abogi).

- `POST /api/heartbeat` (function key): the bot checks in every 5 minutes.
- A timer every 5 minutes: after 15 minutes without a heartbeat, the owner
  gets one Discord direct message; one more when the bot is back.

Settings: `OWNER_ID` (the owner's Discord user id), `TIMEZONE`, `VAULT_URL`
and `TOKEN_SECRET` (the bot token in Key Vault, read with the app's managed
identity). The state is one blob in the app's own storage account.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from typing import Any

import azure.functions as func
import httpx
import watch
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
from azure.storage.blob import BlobServiceClient

app = func.FunctionApp()
API = "https://discord.com/api/v10"
CONTAINER, BLOB = "abogi-watch", "state.json"


def _blob() -> Any:
    if os.environ.get("AzureWebJobsStorage"):
        service = BlobServiceClient.from_connection_string(os.environ["AzureWebJobsStorage"])
    else:  # identity-based storage: AzureWebJobsStorage__accountName
        account = os.environ["AzureWebJobsStorage__accountName"]
        service = BlobServiceClient(f"https://{account}.blob.core.windows.net", credential=DefaultAzureCredential())
    container = service.get_container_client(CONTAINER)
    if not container.exists():
        container.create_container()
    return container.get_blob_client(BLOB)


def _load() -> dict[str, Any]:
    blob = _blob()
    if not blob.exists():
        return watch.fresh()
    try:
        return json.loads(blob.download_blob().readall())
    except ValueError:
        return watch.fresh()


def _save(state: dict[str, Any]) -> None:
    _blob().upload_blob(json.dumps(state), overwrite=True)


def _tell_owner(text: str) -> None:
    vault = SecretClient(vault_url=os.environ["VAULT_URL"], credential=DefaultAzureCredential())
    token = vault.get_secret(os.environ.get("TOKEN_SECRET") or "discord-token").value
    headers = {"Authorization": f"Bot {token}"}
    with httpx.Client(base_url=API, headers=headers, timeout=20) as discord:
        channel = discord.post("/users/@me/channels", json={"recipient_id": os.environ["OWNER_ID"]})
        channel.raise_for_status()
        sent = discord.post(
            f"/channels/{channel.json()['id']}/messages",
            json={"content": text, "allowed_mentions": {"parse": []}},
        )
        sent.raise_for_status()


def _step(decide: Any) -> None:
    state, message = decide(_load(), datetime.now(UTC), os.environ.get("TIMEZONE") or "UTC")
    if message:
        _tell_owner(message)  # before saving: if this fails, the next run tries again
        logging.info("Told the owner: %s", message)
    _save(state)


@app.route(route="heartbeat", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def heartbeat(request: func.HttpRequest) -> func.HttpResponse:
    _step(watch.beat)
    return func.HttpResponse("ok")


@app.timer_trigger(schedule="0 */5 * * * *", arg_name="timer", run_on_startup=False)
def check(timer: func.TimerRequest) -> None:
    _step(watch.check)
