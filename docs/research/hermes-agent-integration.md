# Driving Hermes Agent from another program

- **Date researched:** 2026-11-21 (v0.23.3); updated 2026-12-12 (v1.0.2).
- **Hermes versions examined:**
  - tag `v0.23.3` (stable, published 2026-11-20), commit `caafe5389ae585ef77387a962aee05b1bcf17029` (committed 2026-11-19). Sections 1–7 were first written against this tag.
  - tag `v1.0.2` (stable, published 2026-12-11T08:05:57Z; release date in the notes 2026-12-10), commit `750c82d8c6ea29fe0d431cd71d4baef86692eb64` (committed 2026-12-10; annotated tag object `1b2bfa83bc7b66bfeafaacacaf711e560df19ee6`). Section 8 covers what changed. Statements in sections 1–7 that v1.0.2 makes wrong carry a **Changed in v1.0** note.
- **Question:** How can another program drive Hermes Agent, and what does a GUI (Budha: Python, GTK4, libadwaita, shipped on Flathub without the `org.freedesktop.Flatpak` talk-name) need to know to wrap it well?

## Citation convention

Unless a citation says otherwise, `path:line` refers to the `NousResearch/hermes-agent` repository at commit `caafe53` (tag `v0.23.3`) in sections 1–7, and at commit `750c82d` (tag `v1.0.2`) in section 8 and in every **Changed in v1.0** note. Where the two could be confused, a citation names its commit, as in `path:line@750c82d`.

Docs pages are cited by their source file. At v0.23.3 that is `website/docs/<path>`. **At v1.0.2 the docs source moved** to `apps/docs/content/en/<path>` (a Fumadocs/Next.js app; `apps/docs/README.md`), and `website/` holds only `website/static/api/model-catalog.json`. A v1.0.2 docs citation therefore starts with `apps/docs/content/en/`. Published URLs stay under `/docs/` (`apps/docs/README.md`), but the GitHub API now gives the homepage as `https://hermesagent.com` and the install docs use that host, while `README.md:7-10` still links `hermes-agent.nousresearch.com`. Which host serves the docs is **Unverified**.

I read the code but did not run it. **Unverified** marks a claim I could not confirm from a primary source. **Inference** marks my own reasoning from cited facts.

## Sources

- Repository: https://github.com/NousResearch/hermes-agent (canonical: the GitHub API reports `full_name: NousResearch/hermes-agent`, homepage `https://hermes-agent.nousresearch.com`, license MIT, language Python). The README links back to it (`README.md:12`).
  - **Changed in v1.0:** on 2026-12-12 the GitHub API reports homepage `https://hermesagent.com` and license `NOASSERTION` (see §8.9 for why).
- Releases: https://github.com/NousResearch/hermes-agent/releases, read through the GitHub REST API on 2026-11-21 and again on 2026-12-12 (release notes for v0.23.4, v0.23.5, v0.23.6, v1.0.0, v1.0.1 and v1.0.2). The repository has no CHANGELOG file at either tag; the release notes are the changelog.
- Official docs: https://hermes-agent.nousresearch.com/docs/ (source in `website/docs/`).
- Key docs pages:
  - `website/docs/developer-guide/programmatic-integration.md` (the official "how to drive Hermes from another program" page)
  - `website/docs/developer-guide/gateway-internals.md`
  - `website/docs/developer-guide/acp-internals.md`
  - `website/docs/user-guide/features/acp.md`
  - `website/docs/user-guide/features/api-server.md`
  - `website/docs/reference/cli-commands.md`
  - `website/docs/user-guide/security.md`
  - `website/docs/user-guide/configuration.md`
  - `website/docs/user-guide/sessions.md`
  - `website/docs/developer-guide/session-storage.md`
  - `website/docs/getting-started/installation.md`
  - `website/docs/getting-started/platform-support.md`
  - `website/docs/user-guide/desktop.md`
  - `website/docs/guides/python-library.md`
- Key source files: `acp_adapter/entry.py`, `acp_adapter/server.py`, `acp_adapter/gateway_server.py`, `hermes_cli/gateway_client.py`, `hermes_cli/gateway_chat.py`, `hermes_cli/stream_json.py`, `gateway/control_socket.py`, `gateway/platforms/api_server.py`, `tui_gateway/AGENTS.md`, `tui_gateway/contracts/*.py`, `apps/shared/src/gateway-contract.openrpc.json`, `pyproject.toml`.

---

## 1. What Hermes Agent is

- **What it is:** an LLM agent from Nous Research. It has a terminal UI, a messaging gateway (Telegram, Discord, Slack and others), persistent memory, skills the agent writes for itself, cron jobs and subagents (`README.md:19-31`). It works with many model providers. You switch providers with `hermes model` (`README.md:21`).
- **License:** MIT (`pyproject.toml:13`, `LICENSE`, and the GitHub API license field).
  - **Changed in v1.0:** still MIT (`pyproject.toml:17-18`), but `LICENSE:23-32` adds a "Third-Party Credentials and Fork Notice", and the GitHub API now reports `NOASSERTION`. See §8.9.
- **Language:** Python, with TypeScript front ends. The Ink TUI is in `ui-tui/`, the Electron desktop app in `apps/desktop/` (`apps/desktop/package.json:195` pins `electron` 44.10.2), and a web UI in `web/`. Only Python 3.14 is supported. `requires-python` is `>=3.11,<3.15` only so that old installs can still update (`pyproject.toml:6-11`).
- **Current version:** `v0.23.3`, published 2026-11-20 (GitHub releases API). The version committed in `pyproject.toml` is always `0.0.0`. Release jobs stamp the real version at build time (`pyproject.toml:3`; `website/docs/developer-guide/stable-releases.md:8-9`). `hermes --version` prints it (`website/docs/reference/cli-commands.md:27`).
- **Versioning and release cadence** (from the GitHub releases API):
  - Stable tags were CalVer up to `v2026.9.24` (2026-09-24). From `v0.21.6` (2026-10-08) they are SemVer `0.x`.
  - Stable releases ship every few days: `v0.23.0` on 11-05, `v0.23.1` on 11-10, `v0.23.2` on 11-16, `v0.23.3` on 11-20.
  - Canary prereleases (`vX.Y.Z+canary.<timestamp>`) are published about daily.
  - A source install follows the **stable** channel by default. Users can switch to `main` with `hermes update --set-channel main` (`website/docs/getting-started/updating.md:33-43`).
  - The SemVer version is `0.x`, and the docs announce breaking wire changes between releases (see §2.2). Inference: treat every release as possibly breaking.
  - **Changed in v1.0:** after `v0.23.4` (11-24), `v0.23.5` (11-28) and `v0.23.6` (12-02) came `v1.0.0` (12-08), `v1.0.1` (12-11 00:41Z) and `v1.0.2` (12-11 08:05Z). The version is now `1.x`, but neither the release notes nor the docs declare any wire protocol stable (§8.1). Inference: 1.0 is a product milestone, not an API promise, so the advice to treat every release as possibly breaking still stands.
- **Installation (supported paths):**
  - Linux, macOS and WSL2: `curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash`. Windows: `install.ps1` (`README.md:37-51`; `website/docs/getting-started/installation.md:49-62`).
  - The script clones the source, bootstraps `uv`, and hands dependencies to Hermes' own package manager "PM". PM supplies pinned Python, Node.js, npm, pnpm, ripgrep and FFmpeg, and installs the `all` Python extra (`installation.md:75-88`).
  - Install layout for the POSIX script: code in `~/.hermes/hermes-agent/`, launcher at `~/.local/bin/hermes`, user data in `~/.hermes/`. `HERMES_HOME` overrides the data location (`installation.md:112-125`).
  - Other installs: macOS and Windows desktop bundles, Docker, Nix (Tier 2), and Termux APT (Tier 2) (`installation.md:22-43`; `platform-support.md:13-36`).
  - **Changed in v1.0:** the install one-liners now use `https://hermesagent.com/install.sh` and `install.ps1` (`apps/docs/content/en/getting-started/installation.md:80,87`). A Linux AppImage is a new install path (§8.8).
  - **pip, uv and PyPI installs are explicitly unsupported**: "installs via `pypi` (e.g. `uv tool install hermes-agent`, `pip install hermes-agent`, etc.)" (`website/docs/getting-started/platform-support.md:62`). Brew and AUR are also unsupported (`platform-support.md:60,63`). The Python library guide says Hermes "does not publish a supported wheel or source distribution" (`website/docs/guides/python-library.md:25`).
- **Supported platforms:**
  - Tier 1: macOS on Apple Silicon; Windows 10/11 on x86_64 and aarch64; Linux and WSL2 on x86_64 and aarch64 ("glibc, systemd, FHS ... likely to work"); Docker (`platform-support.md:13-22`).
  - Tier 2: Nix and Termux (`platform-support.md:26-36`).
  - **No official Linux desktop app is released.** "Linux desktop AppImages are built on canary tags as diagnostic artifacts that no release offers yet" (`platform-support.md:49-50`). On Linux, `hermes desktop` builds the Electron app from the source checkout (`website/docs/user-guide/desktop.md:609`).
    - **Changed in v1.0:** the v1.0.2 release notes say the release ships "the Linux AppImages (x64 and arm64)". The v1.0.2 docs still say "no download page lists them yet" (`apps/docs/content/en/getting-started/platform-support.md:21`; `apps/docs/content/en/user-guide/desktop.md:12`). See §8.8.

## 2. Programmatic interfaces

The official page lists three protocols for external programs: ACP, the TUI gateway JSON-RPC, and an OpenAI-compatible HTTP API. It says "all three drive the same `AIAgent` core" (`website/docs/developer-guide/programmatic-integration.md:9-17`). It also says there is **no** `--mode rpc` flag (`programmatic-integration.md:297-299`). Beyond those three, the CLI has non-interactive and JSONL modes, and there is an in-process Python API.

**Architecture fact that affects every option below.** In v0.23.3, sessions and agent execution belong to a per-profile **gateway daemon** (the "owner"). The other surfaces are clients of it:

- The CLI's one-shot and classic launch goes "through the canonical gateway, never AIAgent" (`hermes_cli/gateway_chat.py:1`).
- `hermes acp` is a "viewer" of the gateway daemon (`acp_adapter/entry.py:205-213`; `acp_adapter/gateway_server.py:1`; `acp_adapter/server.py:284-288` routes the default constructor to `GatewayACPAgent`).
- The Ink TUI attaches over WebSocket and "no longer starts `tui_gateway.entry` or owns an agent loop" (`ui-tui/CANONICAL_GATEWAY.md:1-6`; `tui_gateway/AGENTS.md:9-21`).
- The desktop app talks to the same gateway (`website/docs/user-guide/desktop.md:634`).
- `connect_gateway()` "ensures one, starting it if needed". A daemon that a client starts exits on its own once idle (`hermes_cli/gateway_client.py:330-366`).

### 2.1 CLI non-interactive modes

| Mode | What it does | Streams? | Approvals |
|---|---|---|---|
| `hermes chat -q "…" --format stream-json` | One JSON object per stdout line. Event types: `system/init` (model, session_id), `text` (streamed assistant delta), `tool_use` (name, input), `tool_result` (output capped at 5000 chars, `duration_ms`, `is_error`), and a terminal `result` (exit_code, text, token counts, `error`, `replay_gap`). Diagnostics and `session_id:` go to stderr (`website/docs/reference/cli-commands.md:167-187`; confirmed in `hermes_cli/stream_json.py:1-31`, which has `_TOOL_OUTPUT_CAP = 5000`). Requires `-q`/`--query-file` and refuses `--tui` (`stream_json.py:19-30`). | Text deltas and tool start/result: yes. No reasoning events are listed. | None interactive. One-shot `-q` sessions use `approvals.single_query_mode`, default `deny` (`website/docs/user-guide/security.md:51`). |
| `hermes chat --oneshot -q` / `-Q` | Answers and exits. Exit codes: 0 completed, 1 failed/partial/budget, 130 interrupted (`cli-commands.md:189-204`). `--query-file PATH` (`-` = stdin) avoids shell interpretation (`cli-commands.md:129`). | Human text only. | As above. |
| `hermes -z "…"` | Final reply text only, with nothing else on stdout or stderr. `--usage-file` writes a JSON usage and cost report. Different exit codes: 2 failed/partial, 1 "answered nothing" (`cli-commands.md:212-257`). | No. | As above. |
| `hermes-agent --query` | Legacy single-query runner (`cli-commands.md:41-43`; script `agent.legacy_cli:main` at `pyproject.toml:595`). | No. | Not checked. |

Per-run flags that matter for a host (`cli-commands.md:23-39,124-150`):

- `--resume <id|title|latest>`, `--continue`, `--in <dir>`
- `-m/--model`, `--provider`, `-t/--toolsets`, `-s/--skills`, `--max-turns`
- `--yolo` (skip approvals), `--ignore-user-config`, `--ignore-rules`, `--safe-mode`
- `--source <tag>`: "Use `tool` for third-party integrations that should not appear in user session lists"
- `-p/--profile`

Some options are refused on the gateway-backed classic and one-shot path. These include `--image` and `--worktree`; the refusal points to the TUI or Desktop instead (`hermes_cli/gateway_chat.py:14-30`). Note that the reference table still lists `--image` (`cli-commands.md:137`).

**Assessment:** stable and documented, but one-shot only. A host cannot answer approvals, clarify questions or sudo prompts mid-turn, so dangerous commands are denied by default. It does not fit an interactive chat GUI. It does fit a simple first prototype.

### 2.2 TUI gateway JSON-RPC (`hermes-gateway-v1`): the official route for custom desktop hosts

- **Positioning:** "You're writing a custom desktop / web / TUI host and want every Hermes feature (slash commands, approvals, clarify, multi-agent, session branching) → TUI gateway JSON-RPC" (`programmatic-integration.md:277`). It is the backend for the Ink TUI, the Electron Desktop app and the dashboard (`programmatic-integration.md:39`; `tui_gateway/AGENTS.md:3-5`).
- **Transport:** newline-delimited JSON-RPC over WebSocket at `/api/ws`, subprotocol `hermes-gateway-v1` (`tui_gateway/AGENTS.md:27-31`; `programmatic-integration.md:39`).
- **How a local client connects:**
  1. Run `hermes gateway attach --json`. Use `--start` on first launch and `--recover` after the owner dies. Rate-limit `--recover` (`gateway-internals.md:584-596`).
  2. On success it prints one JSON line containing `url` (`ws://127.0.0.1:<port>/api/ws`), `protocols` (`["hermes-gateway-v1", "hermes-gateway-ticket.<ticket>"]`) and `endpoint` (`profile_id`, `instance_id`, `capabilities`, `code_sha`) (`gateway-internals.md:605-615`).
  3. Dial from loopback with **no `Origin` header**, then call `runtime.describe`, then `session.create` or `session.resume` (`gateway-internals.md:610-615`).
  4. The ticket is single-use and expires after 30 s, so mint a new one for every connection and reconnect (`gateway-internals.md:620-627`).
  5. Exit codes 0 and 2–7 report the verdict: incompatible, auth mismatch, deadline, draining/updating, inaccessible (`gateway-internals.md:458-466`).
  6. If `client_code_sha != endpoint.code_sha`, the gateway has outlived `hermes update` and should be restarted (`gateway-internals.md:613-615`).
- **Spawn-free alternative, the local control socket:** a documented "public client contract" with three verbs: `identify`, `resolve-profile` and `session-ticket`. Envelope: one JSON line in, one JSON line out (`gateway-internals.md:479-532`).
  - Socket location on POSIX: `$HERMES_HOME/gateway.sock`, or a `gateway.sock.path` pointer file to `…/hermes-gw-<hash>/control.sock` under `$XDG_RUNTIME_DIR` or the temp dir (`gateway-internals.md:534-556`; `gateway/control_socket.py:33-34,60-81`).
  - Same-user check: the gateway reads the peer uid via `SO_PEERCRED` (`gateway-internals.md:558-562`).
  - Replayable conformance vectors: `apps/shared/src/node/control-socket.vectors.json` (`gateway-internals.md:578-580`).
- **Machine-readable contract:**
  - `apps/shared/src/gateway-contract.openrpc.json` is OpenRPC 1.3.2, title "Hermes TUI/Desktop gateway". It has 263 methods plus `x-canonical-methods`, `x-canonical-namespaces`, `x-server-requests` and `x-notifications`, and is generated from Pydantic models in `tui_gateway/contracts/`.
    - **Changed in v1.0:** 268 methods, 59 canonical methods, 20 server requests, 80 notifications. Nothing was removed (§8.1).
  - TypeScript types are generated alongside it in `apps/shared/src/gateway-contract.generated.ts` (`tui_gateway/AGENTS.md:46-64`).
  - The only ready-made client is Node/TypeScript (`@hermes/shared/gateway-client`) (`programmatic-integration.md:41-82`). **There is no Python client.** Budha would have to write its own. (Still true at v1.0.2, §8.12.)
- **Which methods actually work on the shared socket:**
  - The docs list 112 methods "served by the gateway", 16 "refused (`-32601`)" and 160 "answered by an older handler". The last group has "no owner decision yet ... treat `-32601` ... as 'not available here'" (`programmatic-integration.md:84-105`).
  - The 16 refused methods include `session.close`, `session.delete`, `session.title`, `session.branch`, `session.compress`, `session.usage` and `session.undo` (`programmatic-integration.md:99`).
  - The OpenRPC `x-canonical-methods` list (53 names) is not the list of methods a client may call (`programmatic-integration.md:88`).
  - **Changed in v1.0:** the docs lists are now 120 served, 16 refused (the same 16) and 162 older-handler (`apps/docs/content/en/developer-guide/programmatic-integration.md:99-103`). The docs still say "53 names", but the generated file holds 54 at v0.23.3 and 59 at v1.0.2. Count the file, not the prose (§8.1).
- **Core flow:**
  - `session.create` takes `model`/`provider` overrides and refuses bad pairs with `-32602` (`programmatic-integration.md:115-117`). It also takes `source`/`client` attribution (`programmatic-integration.md:72-80`).
  - `prompt.submit` takes `text`, optional `attachments: [{path, mime}]`, `queued`, `finite` and `unattended` (`tui_gateway/contracts/canonical_sessions.py:249-274`; `gateway-internals.md:103-118`).
  - Other session methods: `session.interrupt`, `session.steer`, `session.resume`, `session.list` (picker mode, cursor paging), `session.transcript` (paged display rows), `session.history` and `session.events.since` (`programmatic-integration.md:101,111`; `canonical_sessions.py:364-376`).
  - Rewind and edit use `prompt.submit` with `truncate_before_row_id` and `confirm_truncate`. A **next-release breaking change** is announced: an unconfirmed deep truncate will be refused with code `4033` (`programmatic-integration.md:119-135`).
    - **Changed in v1.0 (not made):** six stable releases later, v1.0.2 still only logs it. `DEEP_TRUNCATE_ENFORCED = False` (`tui_gateway/methods_prompt.py:455-458`), and the docs still say "the next release will refuse it" (`apps/docs/content/en/developer-guide/programmatic-integration.md:129`).
- **Streaming events (`programmatic-integration.md:137-139`; full list in `tui_gateway/contracts/events.py`):**
  - Text: `message.start`, `message.delta`, `message.interim`, `message.complete`.
  - Reasoning: `reasoning.delta`, `thinking.delta`.
  - Tools: `tool.start`, `tool.generating`, `tool.progress`, `tool.complete` (with diff and todo snapshot).
  - Other: `todo.updated`, `status.update`, `session.usage`, `session.title`, `approval.cancelled`, `sessions.changed`, `skills.changed`, `cron.changed`, and more.
- **Approvals and questions:** these are **server→client JSON-RPC requests**, not events (`programmatic-integration.md:141-154`).
  - Methods: `approval` → `{choice}`, `clarify` → `{answers}`, `sudo`/`secret` → `{value}`, plus vault, connection and desktop bridges.
  - The approval request carries `request_id`, `command` (redacted server-side), `description`, `choices`, `allow_permanent`, `allow_session`, `smart_denied` and `tool_name`. Choices are `once | session | always | deny` (`tui_gateway/contracts/server_requests.py:166-194`).
    - **Changed in v1.0:** the request can also carry `kind` (`command`, `access` or `network`) with `path`, `access`, `host`, `label` and `risk`, and the answer can carry a deny `reason` (§8.6).
  - **A client must call `client.capabilities {"server_requests": true}` once per connection after `gateway.ready`.** Otherwise every approval is failed (withdrawn) immediately. The docs call this change "breaking for existing WebSocket integrations" (`programmatic-integration.md:152`).
  - A client that reconnects gets still-open prompts back in `open_requests` on `session.resume` and `session.events.since` (`programmatic-integration.md:154`). It gets the in-flight turn back in `inflight` (`programmatic-integration.md:156-158`).
  - The canonical socket also exposes `approval.respond` with `prompt_id`, `choice` and `execution_generation` (`canonical_sessions.py:305-333,373`). That is what the ACP viewer uses (`acp_adapter/gateway_server.py:1215`).
- **Multi-client:** several clients can attach to one live session. Streams go to all of them (`programmatic-integration.md:113`).
- **Stdio variant:** the same frames can run over stdio through `python -m tui_gateway.entry` (`programmatic-integration.md:39`). This is not a `hermes` subcommand.
  - The dispatch ledger says the shared WebSocket is the path the project builds on. Ink no longer uses stdio (`ui-tui/CANONICAL_GATEWAY.md:1-6`).
  - `ui-tui/README.md:10-25` still describes the old stdio spawn. **Inconsistent docs.** Treat stdio as legacy (inference).
- **Stability:**
  - Well documented, and the wire is declared in Pydantic and generated. Unknown param keys are rejected (`tui_gateway/AGENTS.md:46-53`).
  - It is also large, changes fast, carries explicit "undecided" method ownership, and has had breaking changes announced in the docs.
  - **Changed in v1.0:** between v0.23.3 and v1.0.2 the contract changed only by adding things. The one announced breaking change (`4033`) was not made. The protocol is still not declared stable (§8.1).
  - It is the richest surface: tokens, reasoning, tool calls and approvals all stream.

### 2.3 ACP (Agent Client Protocol)

- **Launch:** `hermes acp`, `hermes-acp` or `python -m acp_adapter`. JSON-RPC over stdio. Logs go to stderr (`website/docs/user-guide/features/acp.md:96-119`; `pyproject.toml:596`).
  - Dependency: `agent-client-protocol==0.9.0` (`pyproject.toml:450`). It is included in the `all` extra (`pyproject.toml:531-560`), which the source installer installs (`installation.md:79`).
  - The server is started with `acp.run_agent(agent, use_unstable_protocol=True)` (`acp_adapter/entry.py:213`).
- **Methods implemented:**
  - `initialize`, `authenticate`, `new_session`, `load_session`, `resume_session`, `fork_session`, `list_sessions` (paginated, 50 per page) and `cancel` (`acp_adapter/gateway_server.py:140-656`; `acp_adapter/server.py:52`).
  - `prompt`, `set_session_model`, `set_session_mode` and `set_config_option`.
  - Capabilities advertised: `load_session`, image prompts, fork/list/resume (`gateway_server.py:140-149`).
- **Streaming:**
  - Agent message chunks and tool-call events. Tool output is rendered into ACP `Diff`/`ToolCall` content (`programmatic-integration.md:25`; `acp-internals.md:83-126`).
  - Reasoning is forwarded through `step_callback`. `thinking_callback` is `None` (`acp-internals.md:87-91`).
- **Approvals:**
  - Dangerous commands become ACP `request_permission` with allow once, allow for session, allow always and deny (`acp.md:398-428`; `acp-internals.md:105-115`).
  - Timeouts deny. The timeout is `approvals.timeout`, default 300 s (`acp.md:411-413`).
  - Clarify questions use ACP elicitation when the client supports it, and fall back to a permission request otherwise (`gateway_server.py:1162-1175`).
- **Slash commands:** a registered `/command` in prompt text is answered by a gateway verb or refused. It is never sent to the model (`gateway_server.py:25-42`). `/model` sent as a prompt is how ACP switches models (`programmatic-integration.md:290`).
- **Sessions:** persisted to `state.db` and restored across restarts (`acp-internals.md:199`; `acp.md:375-387`).
  - `acp.md:373` still says "in-memory session manager", while `entry.py` says MCP and execution "belong to the daemon; this process is a viewer". **Docs lag code here.**
- **Toolset:** the curated `hermes-acp` toolset excludes messaging and cron management. It can be overridden with `platform_toolsets.acp` (`acp.md:28-60`).
- **Provider auth:** ACP reuses Hermes' configured provider and credentials. It also advertises a terminal-setup auth method (`hermes acp --setup`) (`acp-internals.md:167-176`).
- **Assessment:**
  - A standard protocol with a Python SDK (the same `agent-client-protocol` package). Production users include Zed, VS Code and JetBrains (`programmatic-integration.md:23`).
  - Covers chat, streaming, tools, approvals and session list/resume/fork.
  - Does not cover Hermes-specific management: cron, skills management, memory, profiles, provider setup UI, usage/cost.
  - Non-text prompt blocks are ignored for request text (`acp-internals.md:200`).
  - The "unstable protocol" flag means parts of ACP used here are pre-1.0 upstream. Inference from the flag name. **Unverified** which exact methods depend on it.
  - At v1.0.2 the flag, the SDK pin and the method set are unchanged (§8.3).

### 2.4 OpenAI-compatible HTTP API server

- **Enabling it:**
  - Set `API_SERVER_ENABLED=true` and `API_SERVER_KEY=…` in `~/.hermes/.env`, or `gateway.api_server.*` in `config.yaml`, then run the gateway (`website/docs/user-guide/features/api-server.md:17-40,824-855`).
  - Defaults: `127.0.0.1:8642` (`gateway/platforms/api_server.py:171-184`).
  - It is a platform adapter inside the gateway process (`programmatic-integration.md:15`).
- **Endpoints (`programmatic-integration.md:184-200`; `api-server.md:161-760`):**
  - OpenAI-style: `/v1/chat/completions` (SSE), `/v1/responses`, `/v1/models`, `/v1/capabilities`.
  - Runs: `/v1/runs` (start), `/v1/runs/{id}/events` (SSE), `/approval`, `/clarify`, `/steer`, `/stop`.
  - Sessions REST: `/api/sessions` list/create/get/patch/delete/messages/fork/chat/chat-stream.
  - Discovery: `/v1/skills`, `/v1/toolsets`, `/api/model/options`. Jobs: `/api/jobs`. Health: `/health`.
- **Streaming:** `/v1/runs/{id}/events` carries token deltas, `message.interim`, `tool.started`/`tool.completed` (preview truncated to 500 chars), subagent start/complete, `approval.request`, and terminal `run.*` events (`api-server.md:537-560,672-677`).
- **Approvals:**
  - `POST /v1/runs/{id}/approval` with `{request_id, execution_generation, choice}` (`api-server.md:656-670`).
  - Other API-server sessions fall under `approvals.unattended_mode`, default `deny`. The exception is `/v1/runs` and streaming chat completions, whose client can answer (`security.md:52`).
- **Limits:** no file upload (only inline images), max 100 stored responses (`api-server.md:941-947`).
- **Assessment:**
  - Documented and good for remote or language-neutral use.
  - Requires the user to enable it, set a bearer key, and keep a gateway running.
  - Fewer Hermes-specific events than `hermes-gateway-v1`.

### 2.5 Python library (in-process)

- `from run_agent import AIAgent`, then `agent.chat(...)` or `agent.run_conversation(...)` (`website/docs/guides/python-library.md:34-77`).
- Requires a PM-prepared **source checkout**. There is no supported wheel (`python-library.md:13-25`). Create one `AIAgent` per thread (`python-library.md:220`).
- Product surfaces no longer use it: ACP and the CLI go through the gateway (§2 intro).
- **Not applicable to Budha:** Budha must run in a separate process, and the library needs Hermes' own Python 3.14 environment.

### 2.6 Other surfaces

- **`hermes serve`:** a headless backend server, default port 9119, the same server as `hermes dashboard`. It prints `HERMES_BACKEND_READY port=<port>` on success, and exits 75 with `BACKEND_PORT_IN_USE` when the port is taken (`cli-commands.md:1972-1980`). The desktop app connects to it for **remote** backends (`desktop.md:636-667`). Locally, Desktop uses the gateway directly (`desktop.md:634`).
  - **Changed in v1.0:** `hermes serve` and `hermes dashboard` are deprecated, and their chats run in the agent's gateway by default (`dashboard.sessions: gateway`). A remote backend is now "the Hermes gateway running on the remote machine with the Webapp listener enabled" (default port `9120`) (`apps/docs/content/en/reference/cli-commands.md:109-110`; `apps/docs/content/en/user-guide/desktop.md:728-730`; v1.0.0 release notes, "Upgrade notes"). See §8.10.
- **Messaging gateway adapters** (Telegram, Discord and others): not relevant for a local GUI (`README.md:144-160`).
- **Machine-readable helper commands:** `hermes config get <key> --json`, `hermes sessions refresh-prompts --json`, `hermes clipboard image --out PATH --json` (`cli-commands.md:1410,1878-1894`; `programmatic-integration.md:280`).

## 3. Sessions, memory, skills on disk

- **Home directory:**
  - `get_hermes_home()` resolves a context override first, then `HERMES_HOME`, then `~/.hermes` (Linux and macOS) or `%LOCALAPPDATA%/hermes` (Windows) (`website/docs/developer-guide/session-storage.md:16-24`).
  - Named profiles live at `~/.hermes/profiles/<name>/`, each with its own `config.yaml`, `.env`, `SOUL.md`, memories, sessions, skills, cron and `state.db` (`website/docs/user-guide/profiles.md:11`; `session-storage.md:26-32`).
  - Subprocess spawners "should pass `HERMES_HOME` explicitly" (`session-storage.md:41-45`).
- **Sessions:**
  - All sessions (CLI, TUI, gateway, ACP) are stored in SQLite at `$HERMES_HOME/state.db`, in WAL mode, with FTS5 search. Tables: `sessions`, `messages`, `messages_fts` (`website/docs/user-guide/sessions.md:1149-1193`).
  - Schema version is **31**, with a migration history of frequent column additions (`session-storage.md:332-362`).
  - `~/.hermes/sessions/sessions.json` is only a legacy routing mirror. `sessions/saved/*.json` holds `/save` exports. Legacy `*.jsonl` files are no longer read (`sessions.md:1160-1185`).
- **Listing and resuming from outside:**
  - CLI: `hermes sessions list|browse|export|delete|rename|prune|archive|stats` (`cli-commands.md:1868-1894`). Resume with `hermes --resume <id|title|latest>` (`cli-commands.md:28`).
  - Gateway: `session.list` (picker fields, `query`, cursor paging), `session.transcript` and `session.resume` (`programmatic-integration.md:111`).
  - ACP: `list_sessions`, `load_session` and `resume_session` (§2.3).
  - HTTP: `/api/sessions*` (§2.4).
  - Session browsing opens `state.db` read-only, and the gateway owns schema reconciliation (`session-storage.md:313-330`). Inference: a GUI should not write `state.db` directly. Reading it directly would couple Budha to a schema that changes often.
- **Memory:**
  - `$HERMES_HOME/memories/MEMORY.md` (2,200-char limit) and `USER.md` (1,375 chars). Entries are separated by `§`. The agent writes both through the `memory` tool. They are injected as a frozen snapshot at session start (`website/docs/user-guide/features/memory.md:17-20,27-54`; `website/docs/user-guide/which-file-does-what.md:15-18`).
  - `SOUL.md` (persona) is at `$HERMES_HOME/SOUL.md` (`which-file-does-what.md:15`).
- **Skills:**
  - `$HERMES_HOME/skills/<category>/<name>/SKILL.md` is the source of truth. Extra read locations come from `skills.external_dirs` (`website/docs/user-guide/features/skills.md:11,339-353,411-425`).
  - `GET /v1/skills` lists skills over HTTP (`api-server.md:745-760`).
- **Other directories:** `cron/`, `logs/` and `auth.json` (OAuth credentials) (`website/docs/user-guide/configuration.md:19-32`).

## 4. Configuration

- **Files:**
  - `$HERMES_HOME/config.yaml` holds non-secret settings.
  - `$HERMES_HOME/.env` holds API keys and secrets.
  - `$HERMES_HOME/auth.json` holds OAuth credentials such as Nous Portal (`configuration.md:19-32`).
  - Precedence: CLI args, then `config.yaml`, then `.env`, then built-in defaults (`configuration.md:57-68`).
- **Credentials written by Hermes:** `config.yaml` stores only `${VAR}` references, and the value goes to `.env`. Examples: `HERMES_MODEL_API_KEY`, `HERMES_CUSTOM_<HOST>…_API_KEY` (`configuration.md:70-90`). A running gateway re-reads `.env` at the start of every turn (`configuration.md:86`).
- **Supported way to read or write config:**
  - `hermes config get <key> [--json] [--raw]` and `hermes config set <key> <value>`. Dotted keys go to `config.yaml` and `UPPER_SNAKE` names go to `.env`. Values are type-checked, and some names are refused (`HERMES_YOLO_MODE`, `PATH`) (`cli-commands.md:1398-1444`).
  - Over the gateway: `config.get`/`config.set` (served), and `model.options` / `model.save_key` (`programmatic-integration.md:101-103,213-229`).
  - Inference: a GUI should use these rather than edit the YAML itself, because of the validation and secret-routing rules.
- **Providers and models:**
  - `hermes model` is interactive, and `hermes setup` is the full wizard (`README.md:109-119`).
  - The `--provider` flag lists about 40 provider ids (`cli-commands.md:133`).
  - The model picker catalog with pricing and capability hints: `model.options` (RPC) or `GET /api/model/options` (`programmatic-integration.md:207-229`).
  - Mid-session switch: `/model provider:model` via `command.dispatch` (`programmatic-integration.md:284-293`).
- **Environment variables:** the full list is in `website/docs/reference/environment-variables.md`. I did not read it line by line.

## 5. Tool calls and safety

- **Approval modes:** `approvals.mode` is `smart` (default), `manual` or `off` (`security.md:28-65`).
  - `smart` asks an auxiliary LLM. It auto-approves low-risk commands, auto-denies clearly dangerous ones, and escalates the rest to a prompt (`security.md:58`).
  - Timeout is `approvals.timeout`, default 300 s. On timeout the command is denied (fail-closed) (`security.md:196-200`).
  - Headless defaults: `cron_mode`, `single_query_mode` and `unattended_mode` are all `deny` (`security.md:49-52`).
- **Choices:** `once`, `session`, `always` (saved to `command_allowlist` in `config.yaml`) and `deny` (`security.md:264-282,335-345`).
- **Bypass:** `--yolo`, `/yolo` and `HERMES_YOLO_MODE=1` bypass prompts. A hardline blocklist (filesystem wipes, fork bombs, block-device writes) still applies under YOLO (`security.md:67-150`).
- **File writes:** a separate protected-path denylist covers `write_file`/`patch`, with an optional `HERMES_WRITE_SAFE_ROOT` sandbox (`security.md:416-462`).
- **Answering from an external client:**
  - `hermes-gateway-v1`: the `approval` server→client request, or `approval.respond`. Requires `client.capabilities {server_requests:true}` (§2.2).
  - ACP: `request_permission` (§2.3).
  - HTTP: `POST /v1/runs/{id}/approval` (§2.4).
  - CLI one-shot: none, so commands are denied by default (§2.1).
- **Other questions Hermes asks the user** beyond approvals: `clarify` (multiple-choice questions), `sudo` (password), `secret`, vault unlock and MCP setup (`programmatic-integration.md:143-150`). A GUI needs UI for each, or must reply with error `-32601` so the agent fails fast (`programmatic-integration.md:150`).
  - A clarify question waits `agent.clarify_timeout`, default 90 s, at both tags (`website/docs/user-guide/configuration.md:3333-3340@caafe53`; `apps/docs/content/en/user-guide/configuration.mdx:3406-3413@750c82d`). A GUI should show that it will time out.
  - **Changed in v1.0:** the `device.*` server requests are new, and approval requests can now be folder or site requests. See §8.6.
- **Where tools run:** the default terminal backend is `local`, which runs commands "directly on your machine with no isolation" (`configuration.md:346-353`). Commands run on the **host where the gateway runs**. ACP says "Commands and paths run on the gateway host" (`acp.md:80`). Other backends include Docker, SSH, Modal, Daytona and Vercel (`README.md:29`; `configuration.md:333-345`).

## 6. Running from inside a Flatpak sandbox

Hermes' docs say nothing about Flatpak as a host for a Hermes client. The only Flatpak references in the repo are about *launching other* Flatpak apps (`hermes_platform/resolver/known_dirs.py:97-99`; `hermes_cli/browser_connect.py:155`). Everything in this section is **inference** from the facts cited, unless marked otherwise.

**Changed since the first draft (project decision, not a Hermes change):** Budha ships on Flathub **without** the `org.freedesktop.Flatpak` talk-name, so it cannot run host commands. Every route below that needs `flatpak-spawn --host` is therefore closed: `hermes gateway attach`, `hermes acp` and `hermes chat`. The routes left are the control socket plus WebSocket, and the HTTP API. At v1.0.2 the docs and code still say nothing about Flatpak (§8.10).

- **Hermes cannot be bundled into Budha's Flatpak in a supported way.**
  - PyPI, pip and uv installs are unsupported (`platform-support.md:62`).
  - The supported Linux install is the source script into `~/.hermes`, with a PM-managed Python 3.14, Node, ripgrep, FFmpeg and Chromium (`installation.md:75-88`).
  - So Budha should treat Hermes as a separately installed **host** program and drive it across the sandbox boundary.
- **Running Hermes inside the sandbox would also be the wrong place for its tools.** With the `local` backend, the agent's shell commands would run inside Budha's sandbox and not on the user's machine (`configuration.md:346-353`).
- **Ways across the boundary:**
  - **Spawning host commands** (`hermes gateway attach --json`, `hermes acp`, `hermes chat …`) needs `flatpak-spawn --host`. That needs the `--talk-name=org.freedesktop.Flatpak` permission, which in effect gives full host command execution. This is Flatpak behaviour, not a Hermes source, so it is **unverified here**.
  - The launcher is at `~/.local/bin/hermes` (`installation.md:116`), which may not be on the `PATH` that `flatpak-spawn --host` sees (**unverified**).
  - **WebSocket:** the ticketed URL is `ws://127.0.0.1:<port>/api/ws` (`gateway-internals.md:607-610`). Reaching host loopback needs `--share=network`.
  - **Control socket without spawning:** the socket is at `$HERMES_HOME/gateway.sock`, or reached through a pointer to `…/hermes-gw-<hash>/control.sock` under `$XDG_RUNTIME_DIR` or the temp dir (`gateway/control_socket.py:60-81`). The client must canonicalize paths and check ownership and modes (`gateway-internals.md:534-556`).
    - From a sandbox, that needs filesystem access to `~/.hermes` and to the runtime-dir location.
    - It is unknown whether the sandbox's view of path, owner and mode checks will match what the gateway expects. **Unverified; needs a test.**
    - The gateway checks the peer uid via `SO_PEERCRED` (`gateway-internals.md:558-562`). Flatpak maps the same uid, so this should pass (**unverified**).
    - **Changed in v1.0:** a direct `gateway.sock` that still has group or other access (for example on a shared mount that ignores `chmod`) is now replaced by the pointer, if the pointer passes every check (`apps/docs/content/en/developer-guide/gateway-internals.md:578-582`; `gateway/control_socket.py:140-152`). On an ordinary Linux home the socket is still `$HERMES_HOME/gateway.sock`. The pointer and runtime-dir socket are a fallback only (`gateway/control_socket.py:4,63-81`).
  - **Using `hermes gateway attach --json` through `flatpak-spawn --host`** sidesteps the socket-path issues. The cost is one host spawn per connection and reconnect (the 30 s ticket, `gateway-internals.md:620-627`).
  - **ACP over `flatpak-spawn --host hermes acp`** needs only stdio pipes and no network or filesystem permissions. It still needs the Flatpak talk-name permission.
  - **HTTP API** needs only `--share=network`, but the user must enable it and give Budha the bearer key, which lives in the host's `.env` (§2.4).
- **Gateway lifetime:** a client must cope with the owner being absent, starting, draining or updating (`gateway-internals.md:497-510`). A daemon started by `attach --start` without an installed service exits when idle (`gateway-internals.md:598-601`).
  - `desktop.md:634` says the gateway that Desktop starts via `hermes gateway ensure` "has no idle shutdown". **These two docs read as inconsistent.** Check which applies before relying on it.
    - Still inconsistent at v1.0.2 (`apps/docs/content/en/user-guide/desktop.md:696`, compared with `apps/docs/content/en/developer-guide/gateway-internals.md:637-641`). **Changed in v1.0:** new installs now run the gateway at login by default (§8.2). That matters more now, because Budha cannot start a gateway itself.
- **Hermes' own Chromium and computer-use driver** run on the host under the gateway (`installation.md:80-87`). Budha does not need them in its sandbox.

## 7. Implications for Budha

*Revised 2026-12-12 for v1.0.2 and for Budha's constraints: Flathub, no `org.freedesktop.Flatpak` talk-name (so no host commands), and a 0.1 scope of chat only. That scope is a conversation sidebar, streamed replies with reasoning and tool calls, approve or deny, resuming sessions, and a model picker. Items marked **Changed** reverse or remove something in the 2026-11-21 version.*

Recommended integration interfaces, ranked by the facts above:

1. **`hermes-gateway-v1` over WebSocket, bootstrapped through the local control socket.**
   - **Changed:** the bootstrap was `hermes gateway attach --json`. That runs a host command, which Budha cannot do. Budha should instead speak the control socket's public verbs itself: `resolve-profile`, then `session-ticket` with `purpose: "interactive"`. Then it dials `ws_url` with `[ws_protocol, ticket_protocol_prefix + ticket]`, from loopback and with no `Origin` header. It mints a new ticket for every connection and reconnect (`apps/docs/content/en/developer-guide/gateway-internals.md:515-621`). The docs name this as the spawn-free path ("without spawning Python", `gateway-internals.md:517-518`).
   - It is still the documented route for "a custom desktop … host" (`apps/docs/content/en/developer-guide/programmatic-integration.md`, unchanged from §2.2). It covers everything 0.1 needs:
     - Every method on the gateway's served list (`programmatic-integration.md:101`): `runtime.describe`, `session.create`/`session.resume`, `session.list` (picker, stored scope, cursor), `session.transcript`, `prompt.submit`, `session.interrupt`, `approval.respond`, `clarify.respond`, `model.options` and `command.dispatch`.
     - `client.capabilities {server_requests: true}`, which is still required (§8.6). It is answered by the older handler, which an interactive ticket reaches (`programmatic-integration.md:86,103`).
   - What v1.0 changed here: the contract only grew, nothing was removed, and `info.version` is still `"1"` (§8.1). The announced `4033` break has still not happened (§8.1). New installs run a gateway at login by default (§8.2).
   - Risks:
     - Budha must write its own Python client. There is still no Python client or SDK (§8.12).
     - The protocol is **not declared stable**, even at 1.0 (§8.1). Releases still come every few days.
     - **Budha cannot start or restart a gateway** (**Changed:** this used to be `attach --start`/`--recover`). If no candidate socket answers, no gateway is running (`gateway-internals.md:593-595`), and Budha can only tell the user. The same applies when `install_code_sha` differs from `endpoint.code_sha`: the remedy is `hermes gateway restart` (`gateway-internals.md:547,655-657`), which the user must run. A gateway that `attach` started with no service installed exits when idle (`gateway-internals.md:637-641`). Inference: Budha depends on the user's gateway service.
     - Sandbox access (**Changed:** no `flatpak-spawn`): `--share=network` for the loopback WebSocket, plus filesystem access to the socket at `$HERMES_HOME/gateway.sock`. For named agents the candidates are `~/.hermes/profiles/<name>`, then the root (`gateway-internals.md:570-595`). The fallback pointer target lives under `$XDG_RUNTIME_DIR` or the temp dir (`gateway/control_socket.py:63-81`). Inference: exposing `~/.hermes` also exposes `.env` and `auth.json` (§4), which Flathub reviewers may question. Whether `connect()` works through a read-only `--filesystem` grant is **Unverified**.
     - Budha must copy the client-side checks exactly: canonical paths, ownership, modes and the pointer rules (`gateway-internals.md:575-589`). Otherwise the gateway refuses, or Budha trusts a socket it should not.
   - Mitigations from the facts:
     - Test the control-socket client against the replayable vectors in `apps/shared/src/node/control-socket.vectors.json` (`gateway-internals.md:619-621`).
     - Generate Python models from `gateway-contract.openrpc.json`. Ignore unknown result fields, but never send unknown params: the gateway rejects them (`tui_gateway/AGENTS.md:46-53`).
     - Gate on `runtime.describe` capabilities and on the `client.capabilities` result flags. Treat `-32601` as "not available".
     - Answer every server request Budha does not implement (`device.*`, `vault.*`, `terminal.read`, …) with `-32601` (§8.6).
2. **HTTP API server.** (**Changed:** moved up from 3.)
   - It needs only `--share=network`: no host command and no file access. That makes it the fallback if socket access from the sandbox fails, or if reviewers refuse it, and the natural route for remote hosts later.
   - Unchanged at v1.0.2 apart from the profile-to-agent wording (§8.5).
   - Risks: off by default, so the user must turn it on and paste the bearer key into Budha. It has fewer events than (1). The sessions REST API and `/v1/runs` approvals exist (§2.4), but the reasoning stream and the clarify and sudo prompts are thinner than on (1). Whether that is enough for 0.1 is **Unverified**: compare `api-server.md` against the 0.1 spec.
3. **ACP over `hermes acp` stdio.** **Changed: removed for 0.1** (was 2). It needs Budha to spawn `hermes acp` on the host, which requires the talk-name Budha will not request. At v1.0.2 it is also unchanged: still `use_unstable_protocol=True` on `agent-client-protocol==0.9.0` (§8.3).
4. **`hermes chat -q --format stream-json`.** **Changed: removed** (it needs a host spawn too). It was only ever fit for a throwaway prototype.
5. **Python library.** Not viable. It runs in-process, needs a source checkout, and needs Hermes' Python 3.14 environment (still 3.14 only, §8.9).

For config, sessions and skills, use Hermes' interfaces (gateway `config.*`, `session.list`/`session.transcript`, `/v1/skills`) rather than reading `config.yaml`, `.env` or `state.db` directly (§3–4). **Changed:** `hermes config get/set --json` is dropped from this list because it is a host command.

**Terminology (new in v1.0):** Hermes' docs now call a profile an "agent", while the wire still says `profile_id`, `--profile` and `resolve-profile` (§8.4). Record which word Budha uses in `GLOSSARY.md`.

**Open questions for the user:**

- ~~Must Budha ship as a Flatpak? Is the `org.freedesktop.Flatpak` talk-name acceptable?~~ **Changed: decided.** Flathub, and no talk-name. This rules out ACP, `attach` and the CLI.
- **Sandbox file access for the control socket (new):** is `--filesystem=~/.hermes` acceptable, given that it also exposes `.env` and `auth.json`? If not, Budha falls back to the HTTP API with a pasted key. The Flatpak manifest is the user's to write.
- **No gateway running (new):** Budha cannot start one. Should it show instructions (for example "run `hermes gateway install`")? Or is another permission acceptable that could start the user's installed service, such as the systemd user D-Bus API? Whether Hermes' service unit can be started that way, and whether Flathub would accept the permission, is **Unverified**.
- Should Budha require an existing host install of Hermes, or point users to an installer? Budha cannot install Hermes itself without host commands (inference). v1.0.2 adds a Linux AppImage besides `install.sh` (§8.8).
- How many Hermes-specific features are in scope after 0.1 (cron, skills, memory, agents, cost/usage, subagents)? That no longer decides ACP versus the gateway, because ACP is out. It still decides how much of the 268-method surface Budha must track.
- Which Hermes versions will Budha support? Suggestion: a floor of v1.0.x on the stable channel, gated on `runtime.describe` capabilities. The protocol is still not declared stable, and v1.0 → v1.0.2 took three days.
- Are remote Hermes hosts in scope? At v1.0 a remote backend is the gateway's Webapp listener (§8.10). SSH clients have a documented contract (`gateway-ssh-clients.md`), but it means running commands on the remote host over SSH.
- Needs a hands-on test (**done 2026-12-12, see §7.1**; **changed:** the `attach --start` part is dropped): do the control socket's path, ownership and permission checks pass from inside a Flatpak sandbox, with the grant Budha would request? Can a sandboxed client with `--share=network` reach the gateway's `127.0.0.1` WebSocket?

### 7.1 Hands-on sandbox test (2026-12-12)

Run on the maintainer's Fedora 45 machine against a live gateway, Hermes v1.0.2 (`750c82d`), `hermes-gateway.service` active, socket `~/.hermes/gateway.sock` mode 0600. The client was a stdlib Python probe run inside the GNOME 51 runtime with `flatpak run --no-documents-portal --command=python3 org.gnome.Sdk//51` plus the grants below. It sent `resolve-profile`, then `session-ticket` (`purpose: "interactive"`), then a raw WebSocket upgrade to `ws_url` with `[ws_protocol, ticket_protocol_prefix + ticket]`. The ticket was never printed. The probe script is not kept in the repo.

| Sandbox grants | Socket visible | `resolve-profile` | `session-ticket` | WebSocket |
|---|---|---|---|---|
| `--share=network --filesystem=~/.hermes/gateway.sock` | yes | `ready`, attachable, `control: self` | ok, echoes match, `runtime_protocol: 1` | `101`, server selected `hermes-gateway-v1` |
| `--share=network --filesystem=~/.hermes/gateway.sock:ro` | yes | same | same | same |
| `--share=network --nofilesystem=home` | no | `FileNotFoundError` | n/a | n/a |
| `--unshare=network --filesystem=~/.hermes/gateway.sock` | yes | same as row 1 | same as row 1 | `ConnectionRefusedError` (loopback is the sandbox's own) |

Findings:

- **A grant of the socket file alone, read-only, plus `--share=network`, is enough.** The gateway's `SO_PEERCRED` check accepts the sandboxed process as the same user. This answers the §7 open question: Budha does not need `--filesystem=~/.hermes`, so `.env` and `auth.json` stay outside the sandbox.
- The ws_url host was `127.0.0.1`. With `--share=network` the sandbox shares the host's loopback.
- **Not tested:** a file grant binds the socket's inode when the app starts. **Inference:** if the gateway restarts and recreates `gateway.sock`, a running Budha may keep seeing the dead node until it is restarted. That needs a gateway restart to test. The pointer-file fallback (`gateway.sock.path` to a socket under `$XDG_RUNTIME_DIR`) was not exercised either, because this gateway uses the direct socket.
- `flatpak run` needed `--no-documents-portal` here only because this machine's document portal FUSE mount was missing. That is unrelated to Budha.

## 8. Changes in v1.0

*Researched 2026-12-12. Compares tag `v0.23.3` (`caafe53`) with tag `v1.0.2` (`750c82d`). Sources: both trees, the GitHub release notes for v0.23.4, v0.23.5, v0.23.6, v1.0.0, v1.0.1 and v1.0.2, and the docs at both tags. Citations without a commit are at `750c82d`.*

**Release-note caveat.** The v0.23.4–v0.23.6 and v1.0.1 notes are short roll-ups. They say the curated notes ship later (v0.24.0 and v1.1.0) and list items "undocumented here on purpose". The v1.0.0 notes cover everything from v0.23.0, so some of their items predate v0.23.3. One example: "clarify waits 90s, not 1h", although the v0.23.3 docs already say 90 s. Every change below was therefore checked against the two trees, not taken from the notes alone.

### 8.1 `hermes-gateway-v1` (JSON-RPC over WebSocket)

- **Not declared stable.** Nothing in the v1.0.0–v1.0.2 release notes, the docs or `tui_gateway/AGENTS.md` calls the protocol stable or frozen, or promises compatibility. `stable-releases.md` covers only the release process (`apps/docs/content/en/developer-guide/stable-releases.md`). The subprotocol name is still `hermes-gateway-v1` (`programmatic-integration.md:39`). The OpenRPC `info.version` is still `"1"`.
- **The announced breaking change was not made.** An unconfirmed deep truncate is still allowed and only logged: `DEEP_TRUNCATE_ENFORCED = False`, with the comment "The next release flips this to refuse with 4033" (`tui_gateway/methods_prompt.py:455-458,519-533`). The docs text is unchanged (`programmatic-integration.md:129`). Inference: send `confirm_deep_truncate` anyway (Budha 0.1 has no rewind, so this is moot for now).
- **The `client.capabilities {server_requests: true}` requirement is unchanged**, and so is its "breaking for existing WebSocket integrations" wording (`programmatic-integration.md:154`).
- **OpenRPC contract** (`apps/shared/src/gateway-contract.openrpc.json`, counted from the file at both tags):

  | | v0.23.3 | v1.0.2 | Added |
  |---|---|---|---|
  | `methods` | 263 | 268 | `client.activity`, `groups.members.update`, `shared_metrics.desktop_connections`, `shared_metrics.desktop_long_frames`, `vault.update` |
  | `x-canonical-methods` | 54 | 59 | `client.hello`, `inbox.list`, `inbox.read`, `prompt.resume_queue`, `session.worktrees` |
  | `x-server-requests` | 16 | 20 | `device.authorize`, `device.exec`, `device.cancel`, `device.release` |
  | `x-notifications` | 79 | 80 | `plugin.card` |

  Nothing was removed from any list. The docs still say "53 names" (`programmatic-integration.md:88`), which was already wrong at v0.23.3.
- **Docs dispatch lists** (generated): 120 served (was 112), 16 refused (the same 16), 162 older-handler (was 160) (`programmatic-integration.md:97-103`). A new group lists 4 methods that are served only for a session the client holds, plus the `plugin.{plugin_id}.{name}` family (`programmatic-integration.md:95-97,107`).
- **New, optional handshake `client.hello`.** The client's first frame folds `client.capabilities`, one `session.events.since` per session, and the `open_requests` into one round trip. The connection advertises it with `gateway.ready.resumed_handshake`. A backend without it answers `-32601`, and the client keeps the old sequence on the same socket (`tui_gateway/contracts/canonical_hello.py:1-13,30-88`; `tui_gateway/contracts/events.py:74-80`). Inference: Budha can use the old sequence and add `client.hello` later.
- **New optional fields that 0.1 can ignore or use:**
  - `client.capabilities` gained `client` (a self-declared identity `{name, version?, kind?}`) and `device` (`tui_gateway/contracts/liveness.py:99-118`). Its result gained `client_activity` (`liveness.py:134-137`).
  - The rules for client identity and the `client-identity-v1` and `client-activity-v1` capabilities are in `apps/docs/content/en/developer-guide/gateway-local-sessions.md:32-88`.
  - `session.interrupt` gained `hold_queue`, and snapshots carry `queue_held` (`tui_gateway/contracts/canonical_sessions.py:174-176,320-323`; `programmatic-integration.md:135`).
  - `session.create` gained `project_id`, and session info gained `approval_mode` and `terminal_backend` (`canonical_sessions.py:30,132-149`).

### 8.2 `hermes gateway attach --json` and the control socket

- **`attach`:** same flags, the same one-line JSON output (`url`, `protocol`, `protocols`, `ticket`, `endpoint`, `client_code_sha`), the same 30 s single-use ticket and the same exit codes 0 and 2–7 (`apps/docs/content/en/developer-guide/gateway-internals.md:623-692,494-502`). Additions:
  - Every reply carries `start_context.windows_service_session` (Windows only) (`gateway-internals.md:671-685`).
  - A new discovery verdict `profile_runs_elsewhere` (state `inaccessible`) means a plugin runs the agent's backend elsewhere (`gateway-internals.md:473-476`).
  - The v1.0.0 notes list `attach --json` and `hermes gateway tickets` as new ("let your own apps and SSH-tunnel clients connect"). Both already exist at v0.23.3 (§2.2), so that note covers the whole v0.23.0+ window.
- **Control socket:** still a "public client contract" with the same three public verbs, envelope, `protocol: 1`, error strings and security model (`gateway-internals.md:515-621`). Changes:
  - The shared-mount rule (§6): `gateway-internals.md:578-582`; `gateway/control_socket.py:140-152`.
  - `identify` replies can carry `sessions_only` (`gateway/control_socket.py:213-228`).
- **The gateway is the one chat backend, and it now usually runs from login:**
  - Setup asks "Run Hermes in the background at login?" with **Yes** as the default (`gateway-internals.md:380-396`).
  - The installers take `--install-gateway-service` / `--no-gateway-service`. Non-interactive, CI and Docker installs install nothing (`gateway-internals.md:406-414`).
  - `hermes gateway service-status --json` reports the service state without starting anything (`gateway-internals.md:418-433`).
  - v1.0.0 notes, "Upgrade notes": "New installs start Hermes at login … Existing installs are unchanged."
  - Inference: on most new installs a gateway will already be running when Budha opens, which makes a spawn-free client workable. Existing installs may have none.

### 8.3 ACP (`hermes acp`)

- Unchanged in substance. It still runs `acp.run_agent(agent, use_unstable_protocol=True)` (`acp_adapter/entry.py:213`), pins `agent-client-protocol==0.9.0` (`pyproject.toml:471`) and implements the same methods (`acp_adapter/gateway_server.py:140-655`).
- The only code change is that a permission card now closes when the prompt is answered elsewhere or times out (`acp_adapter/gateway_server.py:1140-1151`).
- The docs changed only in wording (`apps/docs/content/en/user-guide/features/acp.md`, `apps/docs/content/en/developer-guide/acp-internals.md`).
- For Budha it is out anyway (§7).

### 8.4 Terminology: "profile" is now "agent" in the docs

- The v1.0.2 docs rename profiles to agents throughout: "An agent is a separate Hermes home directory" (`apps/docs/content/en/user-guide/profiles.md:5-11`; the diffs of `gateway-internals.md`, `api-server.md` and `session-storage.md`).
- Wire and CLI names keep "profile": `profile_id`, `--profile`/`-p`, `resolve-profile`, `~/.hermes/profiles/<name>/`, and `hermes profile …` (`gateway-internals.md:460-462,520-541`; `apps/docs/content/en/getting-started/installation.md:189`).

### 8.5 HTTP API server

- No change in endpoints, defaults or approval flow. The `api-server.md` diff is the profile-to-agent wording, admonition syntax, and one tightening: `X-Hermes-Session-Key` is honoured only with `API_SERVER_KEY` auth (`apps/docs/content/en/user-guide/features/api-server.md:773`).
- New in v1.0.1: `gateway.api_port` pins the gateway's **private** listener port, which defaults to ephemeral (`apps/docs/content/en/user-guide/configuration.mdx:3513-3516`). Inference: Budha does not need it, because the control socket returns `ws_url`.

### 8.6 Approval, clarify and sudo prompts

- **Approval requests have kinds.** `kind` is `command` (the default when absent), `access` (a sandbox asks for a folder: `path`, and `access` of `read` or `read_write`) or `network` (a site: `host`, optional `label`). `risk` is one line of context. An `access` request without `path`, or a `network` request without `host`, is invalid (`tui_gateway/contracts/server_requests.py:176-235`).
  - `ApprovalResult` gained an optional `reason`, used when the user denies an `access` or `network` card (`server_requests.py:229-234`).
  - The choices are still `once | session | always | deny`. The schema allows extra keys (`server_requests.py:216-218`).
  - Inference: Budha's approval dialog should show the folder or site for those kinds, not an empty command.
- **New `device.*` server requests** run commands on the client's own computer ("Execution on this computer"). They are sent **only** to a connection that declared `client.capabilities {device}` (`server_requests.py:412-492`; `liveness.py:115-118`; `apps/docs/content/en/user-guide/features/execution-on-this-computer.md`). Budha should never declare `device`.
  - The docs disagree on the default: the v1.0.0 notes say "Off by default", while `execution-on-this-computer.md:25-29` says an unset agent is on with "Ask every time". This is a Desktop-app setting, so it does not affect Budha.
- **Clarify:** `ClarifyRequestParams` gained an optional `owner`, used for plugin `ctx.ask_choice` (`server_requests.py:43-51`). The 90 s default is not new (§5).
- **sudo:** the `sudo` server request is unchanged (`server_requests.py:248-256`). On the host side the password now reaches only `sudo`, through an askpass helper, on local, SDK and remote backends (v1.0.0 notes, "Terminal and sandboxes").
- **Policy:** a turn Hermes starts by itself now refuses merges, releases and pushes to `main` (v1.0.0 notes, "Approvals and security"; `apps/docs/content/en/user-guide/security.md:267-277`). The approval floor catches more patterns. Neither changes the wire.

### 8.7 Session list, transcript and model catalog

- `session.list` and `session.transcript` have unchanged contracts (`tui_gateway/contracts/canonical_stored_reads.py` has no diff). v1.0.1 made them faster ("faster session listing and resume reads in the TUI gateway", v1.0.1 notes).
- Additive fields elsewhere: a stored-session prune by `ids`/`empty` (`tui_gateway/contracts/canonical.py`); `fork_after_row_id`, `prompt_cache_warm_until` and the client label `kind` (`tui_gateway/contracts/sessions.py`); and new `inbox.list`/`inbox.read` and `session.worktrees` methods (§8.1).
- `session.title` and `session.delete` are still refused on the shared socket (`programmatic-integration.md:99`).
- **Model catalog:** `model.options` keeps its shape. It gained `ModelCapabilities.context_window` and `reasoning_efforts` (`tui_gateway/contracts/config_free_tier_control.py:536-549`). In `ModelOptionProvider`, `usage_levels` was **replaced** by `usage_multipliers`, `usage_basis`, `usage_basis_name` and `usage_free_models` (`config_free_tier_control.py:608-643`). That is the one removed field I found. It affects only usage-window plans.
  - The text on the catalog surfaces is unchanged (`programmatic-integration.md:209-230`).
  - The v1.0.0 notes add a Desktop model picker with "Favorites, sorting and 'Best for' filters" and new default models.

### 8.8 Install methods

- **Linux AppImage released.** The v1.0.2 notes say the release ships "the Linux AppImages (x64 and arm64)". The v1.0.2 docs still say "no download page lists them yet" (`apps/docs/content/en/getting-started/installation.md:18-53`; `platform-support.md:21`).
  - Requirements: glibc 2.35+ on x86_64, 2.39+ on arm64, and FUSE.
  - On first launch it unpacks its payload into `~/.local/share/hermes/bundles/<version>-<commit>-<build time>/` and links `~/.local/bin/hermes`. User data stays in `~/.hermes/` (`installation.md:40-49,145`).
  - Under `--appimage-extract-and-run` the CLI links and the background gateway stop working when the app quits (`installation.md:72`).
- **`install.sh` is still the Linux installer**, now served from `https://hermesagent.com/install.sh` (`installation.md:80`). The layout is unchanged (`installation.md:142`).
- **Still unsupported:** PyPI (`pip`/`uv tool install`), brew and the AUR (`platform-support.md:81-85`). The Python library page is byte-identical to v0.23.3 (`apps/docs/content/en/guides/python-library.md`).
- Desktop bundles no longer include Chromium. It downloads on first use (v1.0.0 notes).
- Existing installs are moved onto the one host gateway automatically (`hermes gateway migrate --multiplex`, run by `hermes update`; `apps/docs/content/en/reference/cli-commands.md:332`).

### 8.9 Python version and licence

- **Python:** unchanged. `requires-python = ">=3.11,<3.15"`, with the comment "we *only* support 3.14" (`pyproject.toml:6-11`).
- **Licence:** still MIT (`pyproject.toml:17-18`; `LICENSE:1-21`). `LICENSE:23-32` adds a "Third-Party Credentials and Fork Notice": forks and redistributions "need their own Google Cloud OAuth client and must not reuse Nous Research's Google Cloud OAuth Client ID", and the MIT grant "does not grant permission to reuse Nous Research's registered client credentials".
  - The GitHub API now reports the licence as `NOASSERTION`. Inference: GitHub's detector no longer matches plain MIT because of the extra text.
  - Inference: Budha neither bundles nor forks Hermes, so the notice does not bind it. Flathub's licence metadata for Budha is unaffected.

### 8.10 Sandboxes, containers and remote hosts

- **Flatpak:** not mentioned anywhere in the v1.0.2 docs or code, except a plugin manifest `kind: flatpak` for *launching* Flatpak apps (`apps/docs/content/en/developer-guide/plugins/application-declarations.md:62,72`).
- **Plugin sandboxes:** a plugin can run an agent's whole backend in a sandbox. Folder and site requests from it arrive as `access` and `network` approvals (§8.6; v1.0.0 notes, "Plugins can run a profile's backend in a sandbox").
- **Docker:** the control socket handles Docker Desktop bind mounts that ignore `chmod` (§8.2).
- **Remote hosts:**
  - A remote backend is now the gateway's Webapp listener (`hermes webapp --host … --no-open`, default port `9120`). `hermes serve` (port 9119) is deprecated (`apps/docs/content/en/user-guide/desktop.md:728-730`; `cli-commands.md:109-110`).
  - Desktop attaches SSH connections to the host's existing gateway (v1.0.0 notes).
  - The SSH client contract (`apps/docs/content/en/developer-guide/gateway-ssh-clients.md`) changed only in wording.
  - "Execution on this computer" lets a remote agent act on the Desktop machine through `device.*` (§8.6).
  - Whether a third-party client may use the Webapp listener's WebSocket, and with which credential, is not documented as a public contract (**Unverified**).
- **Isolation:** Linux foreground commands now run in their own systemd scope (v1.0.0 notes, "Gateway housekeeping"). Not relevant to the client.

### 8.11 Flatpak-specific facts for Budha (inference from 8.1–8.10)

- Nothing in v1.0 adds or removes a way across the sandbox boundary. The spawn-free path (control socket plus loopback WebSocket) was already public at v0.23.3 and is unchanged at v1.0.2.
- What changed is that the gateway now usually runs from login (§8.2), so the spawn-free path more often finds a gateway to attach to.

### 8.12 Python client SDK

- **None.** At v1.0.2 the only gateway client is still the Node `@hermes/shared/gateway-client` (`programmatic-integration.md:41-82`).
- `hermes_agent/` holds only a module-rename compatibility layer (`hermes_agent/__init__.py:1`). `ui-tui/src/sdk/` is a TUI widget SDK. `hermes_cli/gateway_client.py` is internal to the CLI.
- No docs page mentions a Python client. Budha still writes its own, and the control-socket vectors and the OpenRPC file are its test and model sources.
