"""Client side of Hermes' local control socket (protocol 1).

The control socket is how a local app finds the gateway that serves an agent
and gets a one-time ticket for its WebSocket, without starting any process.
Contract: Hermes' developer guide, "Local control socket (public client
contract)", pinned by tests/data/control-socket.vectors.json.
"""

import hashlib
import json
import os
import socket
import stat
from dataclasses import dataclass, field
from pathlib import Path

PROTOCOL = 1


def build_request(
    verb: str,
    request_id: int,
    *,
    home: str | None = None,
    profile_id: str | None = None,
    instance_id: str | None = None,
    refuse_restart_wait: bool = False,
) -> dict:
    """The one JSON object sent for `verb` on a fresh connection."""
    if verb == "resolve-profile":
        params = {"home": home}
    elif verb == "session-ticket":
        params = {"profile_id": profile_id, "instance_id": instance_id, "purpose": "interactive"}
        if refuse_restart_wait:
            params["restart_wait"] = "refuse"
    else:
        raise ValueError(f"not a public verb: {verb}")
    return {"protocol": PROTOCOL, "id": request_id, "verb": verb, "params": params}


# Results of reading a reply. Which one comes back decides what Budha does
# next: dial the endpoint, wait and retry, or tell the user.


@dataclass(frozen=True)
class Endpoint:
    """A gateway that will accept a connection for the agent."""

    profile_id: str
    instance_id: str
    ws_url: str
    ws_protocol: str
    ticket_protocol_prefix: str


@dataclass(frozen=True)
class Ticket:
    """A one-time credential for the gateway's WebSocket."""

    value: str = field(repr=False)  # a credential: never logged
    expires_in_seconds: int


@dataclass(frozen=True)
class NoGateway:
    """No gateway answers for the agent: Hermes is not running, or not installed."""


@dataclass(frozen=True)
class Grant:
    """Everything needed to open the gateway's WebSocket once."""

    ws_url: str
    ws_protocol: str
    protocols: tuple[str, ...] = field(repr=False)  # carries the ticket
    profile_id: str
    instance_id: str


@dataclass(frozen=True)
class NotAttachable:
    """A gateway exists but cannot take a connection now (starting, ending, parked, ...)."""

    message: str


@dataclass(frozen=True)
class TooOld:
    """The gateway predates `resolve-profile`, so it is older than Budha supports."""


@dataclass(frozen=True)
class Refused:
    """The gateway refused the request; `error` is its contract error text."""

    error: str


def read_resolve_reply(reply: dict) -> Endpoint | NotAttachable | TooOld | Refused:
    if not reply.get("ok"):
        error = str(reply.get("error", ""))
        if error.startswith("unknown verb:"):
            return TooOld()
        return Refused(error)
    result = reply["result"]
    endpoint = result.get("endpoint")
    if not result.get("attachable") or not endpoint:
        return NotAttachable(result.get("message") or result.get("state") or "")
    return Endpoint(
        profile_id=endpoint["profile_id"],
        instance_id=endpoint["instance_id"],
        ws_url=endpoint["ws_url"],
        ws_protocol=endpoint["ws_protocol"],
        ticket_protocol_prefix=endpoint["ticket_protocol_prefix"],
    )


def read_ticket_reply(reply: dict, profile_id: str, instance_id: str) -> Ticket | Refused:
    if not reply.get("ok"):
        return Refused(str(reply.get("error", "")))
    result = reply["result"]
    # The contract asks clients to check the echo, so a ticket minted for
    # another agent or a restarted gateway is never used.
    if (
        result.get("profile_id") != profile_id
        or result.get("instance_id") != instance_id
        or result.get("runtime_protocol") != 1
    ):
        return Refused("ticket reply does not match the request")
    return Ticket(value=result["ticket"], expires_in_seconds=result["expires_in_seconds"])


class UnsafeSocket(Exception):
    """A file on the way to the socket failed the contract's ownership or mode checks.

    The contract says to stop here rather than try anything else: the
    socket may not be the user's own gateway.
    """


POINTER_MAX_BYTES = 4096


def find_socket(home: Path) -> Path | None:
    """The control socket for the agent whose home is `home`, or None when no gateway runs.

    Applies the POSIX checks from the contract's "Rendezvous" section.
    """
    candidate = Path(home).resolve()
    try:
        info = os.stat(candidate)
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(info.st_mode) or not _owned(info) or info.st_mode & 0o022:
        raise UnsafeSocket(f"{candidate} must be a folder you own that others cannot write")

    direct = candidate / "gateway.sock"
    problem = None
    try:
        info = os.lstat(direct)
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISSOCK(info.st_mode) or not _owned(info):
            raise UnsafeSocket(f"{direct} is not a socket you own")
        if not info.st_mode & 0o077:
            return direct
        # Shared mounts that ignore chmod leave the socket reachable by
        # others; Hermes then also writes a pointer to a private socket.
        problem = f"{direct} can be reached by other users"

    try:
        target = _read_pointer(candidate)
    except UnsafeSocket:
        if problem:
            raise UnsafeSocket(problem) from None
        raise
    if target is None and problem:
        raise UnsafeSocket(problem)
    return target


def _read_pointer(home: Path) -> Path | None:
    pointer = home / "gateway.sock.path"
    try:
        fd = os.open(pointer, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError as error:  # ELOOP: the pointer is a symlink
        raise UnsafeSocket(f"{pointer} cannot be opened safely: {error.strerror}") from None
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or not _owned(info)
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_size > POINTER_MAX_BYTES
        ):
            raise UnsafeSocket(f"{pointer} must be a private file you own")
        text = os.read(fd, POINTER_MAX_BYTES + 1).decode().strip()
    finally:
        os.close(fd)

    target = Path(text)
    digest = hashlib.sha256(str(home).encode()).hexdigest()[:16]
    if (
        not target.is_absolute()
        or target.name != "control.sock"
        or target.parent.name != f"hermes-gw-{digest}"
    ):
        raise UnsafeSocket(f"{pointer} does not point at this home's private socket")
    _check_private(target.parent, stat.S_ISDIR, 0o700)
    _check_private(target, stat.S_ISSOCK, 0o600)
    return target


def _check_private(path: Path, is_kind, mode: int) -> None:
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        raise UnsafeSocket(f"{path} does not exist") from None
    if not is_kind(info.st_mode) or not _owned(info) or stat.S_IMODE(info.st_mode) != mode:
        raise UnsafeSocket(f"{path} must be private to you (mode {mode:o})")


def _owned(info: os.stat_result) -> bool:
    return info.st_uid == os.getuid()


REPLY_MAX_BYTES = 512 * 1024
TIMEOUT_SECONDS = 5


def default_home() -> Path:
    """The default agent's home: $HERMES_HOME, or ~/.hermes."""
    configured = os.environ.get("HERMES_HOME")
    return Path(configured) if configured else Path.home() / ".hermes"


def find_gateway(home: Path) -> Grant | NoGateway | NotAttachable | TooOld | Refused:
    """Ask the agent's gateway for a WebSocket grant.

    Blocking, with each step bounded by TIMEOUT_SECONDS: run it off the main
    thread.
    """
    home = Path(home).resolve()
    try:
        path = find_socket(home)
    except UnsafeSocket as error:
        return Refused(str(error))
    if path is None:
        return NoGateway()
    try:
        resolved = read_resolve_reply(
            _exchange(path, build_request("resolve-profile", 1, home=str(home)))
        )
        if not isinstance(resolved, Endpoint):
            return resolved
        # The ticket has to come from the same socket that answered.
        ticket = read_ticket_reply(
            _exchange(
                path,
                build_request(
                    "session-ticket",
                    2,
                    profile_id=resolved.profile_id,
                    instance_id=resolved.instance_id,
                ),
            ),
            resolved.profile_id,
            resolved.instance_id,
        )
    except ConnectionRefusedError, FileNotFoundError:
        # A crashed gateway's leftover socket.
        return NoGateway()
    except (OSError, ValueError) as error:
        return Refused(f"control socket: {error}")
    if isinstance(ticket, Refused):
        return ticket
    return Grant(
        ws_url=resolved.ws_url,
        ws_protocol=resolved.ws_protocol,
        protocols=(resolved.ws_protocol, resolved.ticket_protocol_prefix + ticket.value),
        profile_id=resolved.profile_id,
        instance_id=resolved.instance_id,
    )


def _exchange(path: Path, request: dict) -> dict:
    """One request and its reply line; the gateway closes the connection after."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(TIMEOUT_SECONDS)
        conn.connect(str(path))
        conn.sendall((json.dumps(request) + "\n").encode())
        reply = b""
        while not reply.endswith(b"\n"):
            chunk = conn.recv(65536)
            if not chunk:
                break
            reply += chunk
            if len(reply) > REPLY_MAX_BYTES:
                raise ValueError("reply too long")
    return json.loads(reply)
