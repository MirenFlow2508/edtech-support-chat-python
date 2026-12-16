from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class SupportRequest:
    learner_id: str
    course_id: str
    question: str
    deadline: date
    observed_on: date


@dataclass(frozen=True)
class SupportDecision:
    needs_educator_follow_up: bool
    reason: str


class ChatOperations(Protocol):
    def create_channel(self, channel: str) -> dict[str, Any]:
        raise NotImplementedError

    def publish(self, channel: str, event: str, data: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def send_email(self, to: str, subject: str, body: str) -> dict[str, Any]:
        raise NotImplementedError


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url="https://api.infrai.cc/v1"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
                "X-Request-Key": str(uuid.uuid4()),
            },
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=15) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
            except URLError as error:
                raise RuntimeError(f"Infrai transport error: {error.reason}") from error

            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                if status == 429 and attempt < 2:
                    retry_after = response.headers.get("Retry-After", "") if "response" in locals() else ""
                    delay = float(retry_after) if retry_after.isdigit() else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise RuntimeError("Infrai request retry limit reached")

    def create_channel(self, channel: str) -> dict[str, Any]:
        return self._request("POST", "/realtime/channel/create", {"channel": channel, "type": "support", "vendor": "infrai"})

    def publish(self, channel: str, event: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/realtime/publish", {"channel": channel, "event": event, "data": data, "account_id": "edtech-support"})

    def send_email(self, to: str, subject: str, body: str) -> dict[str, Any]:
        return self._request("POST", "/email/send", {"to": to, "subject": subject, "body": body})


def decide(request: SupportRequest) -> SupportDecision:
    if request.deadline < request.observed_on:
        return SupportDecision(True, "deadline passed; educator review requested")
    return SupportDecision(False, "deadline is still open")


def handle_leave(request: SupportRequest, educator_email: str, client: ChatOperations) -> SupportDecision:
    decision = decide(request)
    channel = f"course:{request.course_id}:learner:{request.learner_id}"
    client.create_channel(channel)
    event_data = {"request": asdict(request), "decision": asdict(decision)}
    event_data["request"]["deadline"] = request.deadline.isoformat()
    event_data["request"]["observed_on"] = request.observed_on.isoformat()
    client.publish(channel, "support.transcript.closed", event_data)
    transcript = json.dumps(event_data, sort_keys=True, default=str)
    client.send_email(educator_email, f"Course support: {request.course_id}", transcript)
    return decision


def main(educator_email: str | None = None) -> None:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise SystemExit("Set INFRAI_API_KEY before running the example")
    educator_email = educator_email or os.environ.get("EDUCATOR_EMAIL")
    if not educator_email:
        raise SystemExit("Pass educator_email or set EDUCATOR_EMAIL before running the example")
    request = SupportRequest("learner-42", "algebra-101", "Can I still submit the assignment?", date(2026, 10, 20), date(2026, 10, 28))
    decision = handle_leave(request, educator_email, InfraiClient(key))
    print(json.dumps(asdict(decision), sort_keys=True))


if __name__ == "__main__":
    main()
