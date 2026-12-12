"""Hermes: connecting to the gateway, the handshake, and staying connected."""

import pytest

from budha.hermes import rendezvous
from budha.hermes.client import Hermes, Status
from tests.fakes import GRANT, FakeTransport, Gateways, ManualScheduler


class Harness:
    def __init__(self, *gateway_results):
        self.scheduler = ManualScheduler()
        self.transports = []
        self.statuses = []
        self.events = []
        self.gateways = Gateways(*gateway_results)
        self.hermes = Hermes(
            on_status=lambda status, detail=None: self.statuses.append((status, detail)),
            on_event=lambda conversation_id, event: self.events.append((conversation_id, event)),
            find_gateway=self.gateways,
            transport_factory=self.new_transport,
            scheduler=self.scheduler,
        )

    def new_transport(self):
        transport = FakeTransport()
        self.transports.append(transport)
        return transport

    @property
    def transport(self):
        return self.transports[-1]

    @property
    def status(self):
        return self.statuses[-1][0]

    def connect(self):
        self.hermes.start()
        self.scheduler.run()
        self.transport.handshake()
        self.scheduler.run()


@pytest.fixture
def harness():
    return Harness()


def test_it_connects_with_the_grant_from_the_control_socket(harness):
    harness.hermes.start()
    harness.scheduler.run()

    assert harness.status is Status.CONNECTING
    assert harness.transport.opened_with == GRANT


def test_it_advertises_server_requests_and_checks_capabilities_before_connected(harness):
    harness.hermes.start()
    harness.scheduler.run()
    harness.transport.accept()
    harness.transport.event("gateway.ready", {"change_events": True, "replay_epoch": "e1"})
    harness.scheduler.run()

    assert harness.transport.last_request()["method"] == "client.capabilities"
    assert harness.transport.last_request()["params"]["server_requests"] is True
    assert harness.status is Status.CONNECTING

    harness.transport.reply("client.capabilities", {"server_requests": ["approval", "clarify"]})
    harness.scheduler.run()
    harness.transport.reply(
        "runtime.describe",
        {
            "capabilities": [
                "session-transcript-v1",
                "session-list-picker-v1",
                "session-list-cursor-v1",
            ]
        },
    )
    harness.scheduler.run()

    assert harness.status is Status.CONNECTED


def test_a_gateway_missing_a_required_capability_needs_updating(harness):
    harness.hermes.start()
    harness.scheduler.run()
    harness.transport.handshake(capabilities=["session-transcript-v1"])
    harness.scheduler.run()

    assert harness.status is Status.NEEDS_UPDATE
    assert "session-list-picker-v1" in harness.statuses[-1][1]
    assert harness.transport.closed


def test_a_gateway_older_than_the_control_socket_verbs_needs_updating():
    harness = Harness(rendezvous.TooOld())
    harness.hermes.start()
    harness.scheduler.run()

    assert harness.status is Status.NEEDS_UPDATE


def test_no_gateway_is_reported_and_retried():
    harness = Harness(rendezvous.NoGateway(), GRANT)
    harness.hermes.start()
    harness.scheduler.run()

    assert harness.status is Status.NO_GATEWAY
    assert harness.transports == []

    harness.scheduler.advance(5)
    harness.transport.handshake()
    harness.scheduler.run()

    assert harness.status is Status.CONNECTED


def test_a_refusal_is_reported_as_no_gateway_with_its_reason():
    harness = Harness(rendezvous.Refused("PermissionError: bootstrap binding rejected"))
    harness.hermes.start()
    harness.scheduler.run()

    assert harness.statuses[-1] == (
        Status.NO_GATEWAY,
        "PermissionError: bootstrap binding rejected",
    )


def test_a_dropped_connection_reconnects_with_a_fresh_ticket(harness):
    harness.connect()

    harness.transport.drop()
    harness.scheduler.run()

    assert harness.status is Status.RECONNECTING
    harness.scheduler.advance(1)
    assert len(harness.transports) == 2
    assert harness.gateways.calls == 2
    harness.transport.handshake()
    harness.scheduler.run()
    assert harness.status is Status.CONNECTED


def test_reconnecting_backs_off_between_attempts(harness):
    harness.connect()
    harness.transport.drop()
    harness.scheduler.run()

    delays = []
    for _ in range(6):
        delays.append(harness.scheduler.pending_delays()[0])
        harness.scheduler.advance(delays[-1])
        harness.transport.fail_to_open()
        harness.scheduler.run()

    assert delays == sorted(delays)
    assert delays[0] <= 1 and max(delays) <= 15


def test_a_gateway_gone_for_long_while_reconnecting_shows_no_gateway():
    harness = Harness(GRANT, rendezvous.NoGateway())
    harness.connect()
    harness.transport.drop()
    harness.scheduler.run()

    harness.scheduler.advance(10)
    assert harness.status is Status.RECONNECTING

    harness.scheduler.advance(30)
    assert harness.status is Status.NO_GATEWAY


def test_stop_closes_the_connection_and_stops_retrying(harness):
    harness.connect()

    harness.hermes.stop()
    harness.scheduler.advance(60)

    assert harness.transport.closed
    assert len(harness.transports) == 1


@pytest.mark.parametrize("method", ["sudo", "secret", "device.exec", "terminal.read"])
def test_requests_budha_does_not_support_are_refused_at_once(harness, method):
    harness.connect()

    harness.transport.push({"jsonrpc": "2.0", "id": "srq-7", "method": method, "params": {}})

    answer = harness.transport.sent[-1]
    assert answer["id"] == "srq-7"
    assert answer["error"]["code"] == -32601


def test_a_drop_during_the_handshake_retries(harness):
    harness.hermes.start()
    harness.scheduler.run()
    harness.transport.accept()
    harness.transport.event("gateway.ready", {"change_events": True, "replay_epoch": "e1"})
    harness.transport.drop()
    harness.scheduler.advance(5)

    assert len(harness.transports) == 2
