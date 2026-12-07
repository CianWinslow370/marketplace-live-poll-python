"""Live marketplace poll workflow using Infrai realtime REST endpoints."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


class InfraiError(RuntimeError):
    """A business result returned inside the Infrai response envelope."""

    def __init__(self, error: Any, status: int) -> None:
        super().__init__(str(error))
        self.error = error
        self.status = status


@dataclass(frozen=True)
class SellerAsset:
    asset_id: str
    title: str
    price: int


@dataclass(frozen=True)
class BuyerUpdate:
    buyer_id: str
    option: str


@dataclass(frozen=True)
class PollResult:
    option: str
    votes: int
    handoff: str


Transport = Callable[[str, str, dict[str, Any], dict[str, str]], tuple[int, dict[str, Any], dict[str, str]]]


class InfraiRealtime:
    """Minimal envelope-aware client for the two realtime writes used here."""

    def __init__(self, key: str, transport: Transport | None = None) -> None:
        self.key = key
        self.transport = transport or self._send
        self.base_url = "https://api.infrai.cc/v1"

    def _send(self, method: str, path: str, body: dict[str, Any], headers: dict[str, str]) -> tuple[int, dict[str, Any], dict[str, str]]:
        request = urllib.request.Request(
            f"https://api.infrai.cc{path}",
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return response.status, json.loads(response.read()), dict(response.headers)
        except urllib.error.HTTPError as response:
            return response.code, json.loads(response.read()), dict(response.headers)

    def _request(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(3):
            try:
                status, envelope, response_headers = self.transport(method, path, body, headers)
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt == 2:
                    raise RuntimeError("transport request failed") from exc
                time.sleep(2**attempt)
                continue
            if not envelope.get("ok"):
                raise InfraiError(envelope.get("error"), status)
            if status == 429:
                if attempt == 2:
                    raise RuntimeError("request rate limit reached")
                delay = float(response_headers.get("Retry-After", 2**attempt))
                time.sleep(delay)
                continue
            if status >= 500:
                if attempt == 2:
                    raise RuntimeError("server request failed")
                time.sleep(2**attempt)
                continue
            return envelope
        raise RuntimeError("request did not complete")

    def create_channel(self, channel: str) -> dict[str, Any]:
        return self._request("POST", "/v1/realtime/channel/create", {"channel": channel, "type": "public", "vendor": "infrai"})

    def publish(self, channel: str, event: str, data: dict[str, Any], account_id: str) -> dict[str, Any]:
        return self._request("POST", "/v1/realtime/publish", {"channel": channel, "event": event, "data": data, "account_id": account_id})


class MarketplacePoll:
    def __init__(self, client: InfraiRealtime, asset: SellerAsset, channel: str, required_votes: int = 2) -> None:
        self.client = client
        self.asset = asset
        self.channel = channel
        self.required_votes = required_votes
        self.votes: dict[str, set[str]] = {}

    def start(self) -> dict[str, Any]:
        return self.client.create_channel(self.channel)

    def record_update(self, update: BuyerUpdate) -> PollResult:
        self.votes.setdefault(update.option, set()).add(update.buyer_id)
        option, voters = max(self.votes.items(), key=lambda item: len(item[1]))
        result = PollResult(option, len(voters), "ready" if len(voters) >= self.required_votes else "open")
        self.client.publish(self.channel, "poll.updated", {"asset_id": self.asset.asset_id, "option": result.option, "votes": result.votes, "handoff": result.handoff}, f"poll:{self.asset.asset_id}")
        return result


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    poll = MarketplacePoll(InfraiRealtime(key), SellerAsset("lamp-42", "Desk lamp", 48), "marketplace-session-lamp-42")
    print(poll.start())
    print(poll.record_update(BuyerUpdate("buyer-1", "buy")))
    print(poll.record_update(BuyerUpdate("buyer-2", "buy")))


if __name__ == "__main__":
    main()
