# 03: Gateway connection

Milestone 0.1.0. Spec items 1, 3, 4 and 16. ADR 0001.

- Speak JSON-RPC 2.0 over a libsoup WebSocket opened with the grant from ticket 02: no `Origin` header, and the required subprotocols, after checking that the server selected the protocol.
- Match responses to requests by id.
- Pass `event` notifications on.
- Answer the gateway's own requests: `approval` and `clarify` go to the app, and everything else gets `-32601`.
- After `gateway.ready`, call `client.capabilities {server_requests: true}`, then `runtime.describe`. If a required capability is missing, report "Hermes needs updating".
- On disconnect, report it and reconnect with backoff, minting a new ticket each time.

Keep the transport behind a narrow interface so tests can drive the connection with scripted frames, without GTK or a network.
