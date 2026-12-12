"""Budha's control-socket client checked against Hermes' published vectors."""

import json
from pathlib import Path

import pytest

from budha.hermes import rendezvous

VECTORS = json.loads((Path(__file__).parent / "data" / "control-socket.vectors.json").read_text())

# Concrete stand-ins for the vectors' placeholders.
VALUES = {
    "$HOME": "/home/user/.hermes",
    "$ROOT": "/home/user/.hermes",
    "$SEC": "/home/user/.hermes/profiles/work",
    "$FOREIGN": "/srv/elsewhere",
    "$INSTANCE": "instance-1",
    "$OTHER_INSTANCE": "instance-2",
    "$BOOT_SHA": "a" * 40,
    "$TICKET": "t" * 43,
    "$INSTALL_SHA": "a" * 40,
    "$VERBS": ["identify", "session-ticket"],
}


def fill(value):
    if isinstance(value, str):
        return VALUES.get(value, value)
    if isinstance(value, list):
        return [fill(v) for v in value]
    if isinstance(value, dict):
        return {k: fill(v) for k, v in value.items()}
    return value


def vectors_with(key):
    return [
        pytest.param(fill(v), id=v["name"])
        for v in VECTORS["vectors"]
        if key in v.get("client", {})
    ]


@pytest.mark.parametrize("vector", vectors_with("builds_request"))
def test_builds_the_request_the_gateway_expects(vector):
    args = dict(vector["client"]["builds_request"])
    verb = args.pop("verb")

    assert rendezvous.build_request(verb, request_id=1, **args) == vector["request"]


def outcome_name(result):
    """The vectors' name for a result (grant, endpoint, not_attachable, legacy, refused:<error>)."""
    match result:
        case rendezvous.Ticket():
            return "grant"
        case rendezvous.Endpoint():
            return "endpoint"
        case rendezvous.NotAttachable():
            return "not_attachable"
        case rendezvous.TooOld():
            return "legacy"
        case rendezvous.Refused(error=error):
            return "refused:" + error
    raise AssertionError(f"unexpected result {result!r}")


@pytest.mark.parametrize("vector", vectors_with("outcome"))
def test_reads_each_reply_as_the_contract_says(vector):
    request, reply = vector["request"], vector["reply"]
    if request["verb"] == "resolve-profile":
        result = rendezvous.read_resolve_reply(reply)
    else:
        params = request["params"]
        result = rendezvous.read_ticket_reply(reply, params["profile_id"], params["instance_id"])

    assert outcome_name(result) == vector["client"]["outcome"]


def test_a_ticket_reply_for_another_instance_is_refused():
    reply = {
        "ok": True,
        "protocol": 1,
        "id": 1,
        "result": {
            "ticket": "t" * 43,
            "expires_in_seconds": 30,
            "instance_id": "instance-2",
            "profile_id": "/home/user/.hermes",
            "runtime_protocol": 1,
        },
    }

    result = rendezvous.read_ticket_reply(reply, "/home/user/.hermes", "instance-1")

    assert isinstance(result, rendezvous.Refused)


def test_a_ticket_never_appears_in_its_repr():
    ticket = rendezvous.Ticket(value="secret-ticket-value", expires_in_seconds=30)

    assert "secret-ticket-value" not in repr(ticket)
