# 02: Find the gateway and get a ticket

Milestone 0.1.0. Spec items 1–3. ADR 0001.

Implement the client side of Hermes' local control socket for POSIX:

- Find the candidate socket. For the default agent the home is `$HERMES_HOME`, or `~/.hermes` when that is unset. Apply the ownership and mode checks from the contract, including the pointer-file fallback.
- Send `resolve-profile`, then `session-ticket` with `purpose: "interactive"`, using the one-request envelope.
- Return one of three results: a connection grant (`ws_url`, protocols, `profile_id`, `instance_id`), "no gateway", or a refusal with Hermes' reason.

Test against Hermes' published `control-socket.vectors.json`, copied into `tests/data/` with its source commit noted, and against a fake socket server in tests. The ticket is never logged.
