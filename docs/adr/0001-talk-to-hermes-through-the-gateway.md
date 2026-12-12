# Talk to Hermes through the gateway protocol, found via its control socket

Budha connects to the user's running Hermes gateway over `hermes-gateway-v1` (JSON-RPC on a loopback WebSocket). It gets a one-time ticket by speaking the gateway's local control socket directly (`resolve-profile`, then `session-ticket`), rather than running `hermes gateway attach --json`. Hermes' docs name the gateway as the route for a custom desktop app, and it is the only one that carries everything 0.1 needs: streamed reasoning and tool calls, approvals, clarifications, the conversation list and transcripts, and the model list. The control socket is the documented way to connect without starting a process on the host, which ADR 0002 forbids.

## Considered options

- **ACP (`hermes acp` over stdio):** simpler and standard, but Budha would have to start it on the host, and it lacks Hermes-specific features.
- **HTTP API server:** needs only network access, but it is off by default, needs the user to copy a key across, and carries fewer events. Kept as the fallback route and the likely path to remote Hermes later.
- **`hermes chat -q`, or importing Hermes as a library:** one-shot with no approvals, or tied to Hermes' own Python environment.

## Consequences

- The protocol is not declared stable, even at Hermes 1.0. Budha requires Hermes 1.0 or newer, turns features on from the capabilities the gateway reports, and treats "method not found" as "not available".
- Budha cannot start or restart a gateway. When none answers, it shows the user how to start one.
- There is no Python client for the protocol, so Budha writes its own behind a single module boundary. It is checked against the request and reply examples Hermes publishes.

Decided 2026-12-12 by recommendation; the user delegated the grilling answers. Evidence: `docs/research/hermes-agent-integration.md` §7–8.
