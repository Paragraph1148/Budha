"""JSON-RPC 2.0 framing for the gateway's WebSocket.

Three kinds of frame arrive: replies to Budha's requests, `event`
notifications, and requests from the gateway (approvals, clarifications and
others) that Budha must answer with a reply carrying the same id.
"""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Failure:
    """Why a call to Hermes did not succeed. `code` is the JSON-RPC error code, if any."""

    message: str
    code: int | None = None


METHOD_NOT_FOUND = -32601


class RpcConnection:
    def __init__(self, send, on_event, on_request):
        """`send(text)` writes one frame. `on_event(params)` gets each event's params.
        `on_request(id, method, params, respond)` gets each gateway request; call
        `respond(result)` or `respond(error=Failure(...))` exactly once."""
        self._send = send
        self._on_event = on_event
        self._on_request = on_request
        self._next_id = 1
        self._pending = {}

    def request(self, method: str, params: dict, done) -> None:
        """Send a request; `done(result)` gets the result, or a Failure."""
        request_id = self._next_id
        self._next_id += 1
        self._pending[request_id] = done
        self._write({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})

    def receive(self, text: str) -> None:
        frame = json.loads(text)
        if "method" in frame:
            if "id" in frame:
                self._on_request(
                    frame["id"],
                    frame["method"],
                    frame.get("params") or {},
                    self.responder(frame["id"]),
                )
            elif frame["method"] == "event":
                self._on_event(frame.get("params") or {})
            return
        done = self._pending.pop(frame.get("id"), None)
        if done is None:
            return
        if "error" in frame:
            error = frame["error"] or {}
            done(Failure(str(error.get("message", "")), error.get("code")))
        else:
            done(frame.get("result"))

    def fail_all(self, message: str) -> None:
        """Fail every request still waiting for a reply, e.g. when the connection drops."""
        pending, self._pending = self._pending, {}
        for done in pending.values():
            done(Failure(message))

    def responder(self, request_id):
        """A function that answers the gateway request `request_id` once."""

        def respond(result=None, error: Failure | None = None):
            frame = {"jsonrpc": "2.0", "id": request_id}
            if error is not None:
                frame["error"] = {"code": error.code or METHOD_NOT_FOUND, "message": error.message}
            else:
                frame["result"] = result
            self._write(frame)

        return respond

    def _write(self, frame: dict) -> None:
        self._send(json.dumps(frame))
