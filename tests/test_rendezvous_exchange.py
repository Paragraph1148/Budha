"""find_gateway: from an agent home to a WebSocket grant, against a fake gateway socket."""

import json
import os
import socket
import threading

import pytest

from budha.hermes import rendezvous

ENDPOINT = {
    "profile_id": None,  # filled with the home path
    "instance_id": "instance-1",
    "ws_url": "ws://127.0.0.1:9119/api/ws",
    "ws_protocol": "hermes-gateway-v1",
    "ticket_protocol_prefix": "hermes-gateway-ticket.",
}


class FakeGateway:
    """Answers one control-socket request per connection, like Hermes does."""

    def __init__(self, path, answer):
        self.requests = []
        self.answer = answer
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(str(path))
        os.chmod(path, 0o600)
        self.server.listen()
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            with conn:
                request = json.loads(conn.makefile().readline())
                self.requests.append(request)
                reply = self.answer(request)
                reply.setdefault("protocol", 1)
                reply["id"] = request["id"]
                conn.sendall((json.dumps(reply) + "\n").encode())

    def close(self):
        self.server.close()


@pytest.fixture
def home(tmp_path):
    path = tmp_path / "hermes"
    path.mkdir(mode=0o700)
    return path


@pytest.fixture
def gateway(home):
    started = []

    def start(answer):
        fake = FakeGateway(home / "gateway.sock", answer)
        started.append(fake)
        return fake

    yield start
    for fake in started:
        fake.close()


def ready(home):
    def answer(request):
        endpoint = dict(ENDPOINT, profile_id=str(home))
        if request["verb"] == "resolve-profile":
            return {"ok": True, "result": {"attachable": True, "endpoint": endpoint}}
        return {
            "ok": True,
            "result": {
                "ticket": "ticket-value",
                "expires_in_seconds": 30,
                "profile_id": str(home),
                "instance_id": "instance-1",
                "runtime_protocol": 1,
            },
        }

    return answer


def test_no_socket_means_no_gateway(home):
    assert rendezvous.find_gateway(home) == rendezvous.NoGateway()


def test_a_socket_nobody_listens_on_means_no_gateway(home):
    leftover = socket.socket(socket.AF_UNIX)
    leftover.bind(str(home / "gateway.sock"))
    os.chmod(home / "gateway.sock", 0o600)
    leftover.close()

    assert rendezvous.find_gateway(home) == rendezvous.NoGateway()


def test_a_ready_gateway_gives_a_grant_for_its_websocket(home, gateway):
    fake = gateway(ready(home))

    grant = rendezvous.find_gateway(home)

    assert grant.ws_url == "ws://127.0.0.1:9119/api/ws"
    assert grant.ws_protocol == "hermes-gateway-v1"
    assert grant.protocols == ("hermes-gateway-v1", "hermes-gateway-ticket.ticket-value")
    assert [r["verb"] for r in fake.requests] == ["resolve-profile", "session-ticket"]
    assert fake.requests[0]["params"] == {"home": str(home.resolve())}
    assert "ticket-value" not in repr(grant)


def test_a_gateway_still_starting_is_not_attachable(home, gateway):
    gateway(
        lambda request: {
            "ok": True,
            "result": {
                "attachable": False,
                "endpoint": None,
                "message": "gateway starting: not ready",
            },
        }
    )

    assert rendezvous.find_gateway(home) == rendezvous.NotAttachable("gateway starting: not ready")


def test_a_refused_ticket_is_reported(home, gateway):
    def answer(request):
        if request["verb"] == "resolve-profile":
            return ready(home)(request)
        return {"ok": False, "error": "PermissionError: stale runtime instance"}

    gateway(answer)

    assert rendezvous.find_gateway(home) == rendezvous.Refused(
        "PermissionError: stale runtime instance"
    )


def test_an_unsafe_home_is_reported_as_refused(home, gateway):
    gateway(ready(home))
    os.chmod(home, 0o777)

    assert isinstance(rendezvous.find_gateway(home), rendezvous.Refused)


def test_the_default_home_follows_HERMES_HOME(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "custom"))
    assert rendezvous.default_home() == tmp_path / "custom"

    monkeypatch.delenv("HERMES_HOME")
    assert rendezvous.default_home().name == ".hermes"
