"""Fakes for the two seams the Hermes client takes: finding the gateway and the transport.

Also a manual scheduler, so tests decide when callbacks and timers run.
"""

import json

from budha.hermes import rendezvous
from budha.hermes.client import Hermes

GRANT = rendezvous.Grant(
    ws_url="ws://127.0.0.1:9119/api/ws",
    ws_protocol="hermes-gateway-v1",
    protocols=("hermes-gateway-v1", "hermes-gateway-ticket.t"),
    profile_id="/home/user/.hermes",
    instance_id="instance-1",
)

REQUIRED_CAPABILITIES = [
    "session-transcript-v1",
    "session-list-picker-v1",
    "session-list-cursor-v1",
]


class ManualScheduler:
    """Runs callbacks only when the test says so. Threads run inline."""

    def __init__(self):
        self.time = 0.0
        self.queue = []  # (due, order, callback)
        self.order = 0

    def now(self):
        return self.time

    def call_soon(self, callback, *args):
        return self.call_later(0, callback, *args)

    def call_later(self, seconds, callback, *args):
        self.order += 1
        entry = [self.time + seconds, self.order, lambda: callback(*args), False]
        self.queue.append(entry)
        return _Handle(entry)

    def run_in_thread(self, work, done):
        result = work()
        self.call_soon(done, result)

    def run(self):
        """Run everything due now, including what those callbacks schedule."""
        while True:
            due = sorted((e for e in self.queue if e[0] <= self.time), key=lambda e: (e[0], e[1]))
            if not due:
                return
            entry = due[0]
            self.queue.remove(entry)
            if not entry[3]:
                entry[2]()

    def advance(self, seconds):
        target = self.time + seconds
        while True:
            pending = [e for e in self.queue if e[0] <= target and not e[3]]
            if not pending:
                break
            self.time = max(self.time, min(e[0] for e in pending))
            self.run()
        self.time = target
        self.run()

    def pending_delays(self):
        return sorted(e[0] - self.time for e in self.queue if not e[3])


class _Handle:
    def __init__(self, entry):
        self.entry = entry

    def cancel(self):
        self.entry[3] = True


class FakeTransport:
    """Records what the client sends and lets the test play the gateway's side."""

    def __init__(self):
        self.sent = []
        self.opened_with = None
        self.closed = False

    # Transport interface
    def open(self, grant, on_open, on_message, on_closed):
        self.opened_with = grant
        self.on_open, self.on_message, self.on_closed = on_open, on_message, on_closed

    def send(self, text):
        self.sent.append(json.loads(text))

    def close(self):
        self.closed = True

    # Test helpers
    def accept(self):
        self.on_open()

    def fail_to_open(self, reason="refused"):
        self.on_closed(reason)

    def drop(self, reason="gone"):
        self.on_closed(reason)

    def push(self, frame):
        self.on_message(json.dumps(frame))

    def event(self, type_, payload=None, session_id=None):
        params = {"type": type_, "payload": payload or {}}
        if session_id:
            params["session_id"] = session_id
        self.push({"jsonrpc": "2.0", "method": "event", "params": params})

    def last_request(self, method=None):
        for frame in reversed(self.sent):
            if "method" in frame and (method is None or frame["method"] == method):
                return frame
        raise AssertionError(f"no {method or 'request'} was sent; sent: {self.sent}")

    def reply(self, method, result):
        request = self.last_request(method)
        self.push({"jsonrpc": "2.0", "id": request["id"], "result": result})

    def reply_error(self, method, code, message):
        request = self.last_request(method)
        self.push(
            {"jsonrpc": "2.0", "id": request["id"], "error": {"code": code, "message": message}}
        )

    def handshake(self, capabilities=None):
        """Plays a gateway accepting the connection and Budha's handshake."""
        self.accept()
        self.event("gateway.ready", {"change_events": True, "replay_epoch": "e1"})
        self.reply("client.capabilities", {"server_requests": ["approval", "clarify", "sudo"]})
        self.reply(
            "runtime.describe",
            {"capabilities": REQUIRED_CAPABILITIES if capabilities is None else capabilities},
        )


class Gateways:
    """A find_gateway stand-in that returns queued results, then repeats the last one."""

    def __init__(self, *results):
        self.results = list(results) or [GRANT]
        self.calls = 0

    def __call__(self, home):
        self.calls += 1
        if len(self.results) > 1:
            return self.results.pop(0)
        return self.results[0]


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
