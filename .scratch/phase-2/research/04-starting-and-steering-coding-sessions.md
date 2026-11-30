# Starting and steering coding sessions

Research for ticket 04. Checked 2026-11-29 against official docs and the locally installed CLIs (`claude` 2.1.317, `codex-cli` 0.163.0, both in WSL; `--help` only, no session was started, resumed or messaged).

## Answer

Both tools give an outside program a documented loop for sessions the program starts itself: start in a folder, capture an id, resume by id with a new message, read a JSON result. For Claude that is `claude -p --output-format json` plus `--resume <id>`, or the Python Agent SDK. For Codex it is `codex exec --json` plus `codex exec resume <id>`, or the Python SDK / app server. All work with the subscription login and draw on plan limits.

Neither vendor documents a public API for an outside program to type into a session that is live in the desktop app. Claude's Remote Control only serves Anthropic's own clients. The nearest routes are resuming the stored session by id from the CLI, Claude's cross-session messaging, and Codex's `codex queue` and app server. None is verified against a desktop-app session.

## Method by capability

"Own" means a session the program started. "Desktop" means a session currently open in the vendor's desktop app.

### Claude

| Method | Start in folder | Resume by id | Send message | Read result / status | Reaches desktop session? | Auth |
| --- | --- | --- | --- | --- | --- | --- |
| `claude -p` (CLI) | Yes, process cwd | `--resume <id>`, `--continue` | The prompt of each run; `--input-format stream-json` for a long-lived process | `--output-format json` (`result`, `session_id`, `total_cost_usd`) or `stream-json`; exit code | Only by resuming its stored id; concurrent use not safe (see C3) | Subscription login, `CLAUDE_CODE_OAUTH_TOKEN`, or API key |
| Agent SDK (Python) | `ClaudeAgentOptions(cwd=...)` | `resume=`, `continue_conversation=` | `query()`, or `ClaudeSDKClient.query()` repeatedly | Typed messages, `ResultMessage`; `list_sessions()`, `get_session_messages()` | Same as CLI (it runs the CLI binary) | Same as CLI; docs steer products to API keys |
| Background sessions (`claude --bg`) | Yes | `--bg --resume <id>` | Only from a terminal (TTY); refused for piped or JSON runs | `claude agents --json` (`state`: working, blocked, done, failed, stopped), `claude logs <id>` | No (lists CLI sessions) | Stored credentials |
| Remote Control | `claude remote-control` server spawns sessions | `--session-id` | Only from claude.ai/code, mobile app, Desktop | Only in those clients | Yes, but only for Anthropic's clients; no public API | Subscription only; API keys refused |
| Cloud sessions | `claude --cloud "task"` (clones GitHub remote) | n/a | `claude -p "msg" --cloud <session-id>` (queues, does not wait) | `{ok, session_id, url}` only; result read on claude.ai or via `--teleport` | Not a local desktop session | Subscription only |
| Cross-session messaging | No | No | One Claude session messages another via `SendMessage`; per-session inbox socket | Reply via `SendMessage`; idle notice | Probably (docs imply Desktop sessions receive); not across WSL and native Windows | Any provider, same machine |
| Channels (research preview) | No | No | A local MCP server pushes events into a session started with `--channels` | Claude calls the channel's reply tool | No (flag is set at CLI launch) | claude.ai login or Console key |
| Deep links | `claude-cli://open?cwd=...&q=...`, `claude://code/new` | No | Pre-fills the prompt only; never sends | No | Opens the app, cannot send | n/a |

### Codex

| Method | Start in folder | Resume by id | Send message | Read result / status | Reaches desktop session? | Auth |
| --- | --- | --- | --- | --- | --- | --- |
| `codex exec` (CLI) | `-C <dir>` | `codex exec resume <id>` or `--last` | The prompt of each run | `--json` JSONL events (`thread.started` carries `thread_id`), `-o <file>` for last message | Only by resuming its stored id, and only if it shares the same Codex home | Saved ChatGPT login, or `CODEX_API_KEY` |
| Codex SDK (Python `openai-codex`, TS `@openai/codex-sdk`) | Yes | `thread_resume()` / `resumeThread(id)` | `thread.run()` | Return value and events | Same as app server | Signed-in account |
| App server (`codex app-server`) | `thread/start` | `thread/resume` | `turn/start`; `turn/steer` adds to a running turn; `turn/interrupt` | Streamed events, `thread/read`, `thread/list` (with status) | Not documented; see X3 | `apiKey`, `chatgpt`, device code |
| `codex queue` (installed CLI) | No | n/a | `codex queue --thread <id> --message <text>` | None from this command | Unverified; see X4 | Saved login |
| Codex cloud (`codex cloud exec`) | `--env <id>`, a cloud environment | n/a | Not offered | `codex cloud status`, `list`, `diff` | No | ChatGPT login only |
| `codex mcp-server` | Removed | | | | | |

## Detail: Claude

### C1. CLI non-interactive mode

- `-p`/`--print` runs one prompt and exits; exit code 0 on success. `--output-format` is `text`, `json` or `stream-json`. The `json` payload has the text in `result`, plus `session_id`, usage and `total_cost_usd` (a client-side estimate). <https://code.claude.com/docs/en/headless>
- Follow-up: `claude -p "..." --resume "$session_id"` or `--continue` (most recent in the directory). The docs show capturing the id with `--output-format json | jq -r '.session_id'`. Resume by id works from any directory on the same machine; `--resume` also accepts the absolute path of a `.jsonl` transcript. <https://code.claude.com/docs/en/headless#continue-conversations>
- The docs name this as the supported script interface: "pass a session ID to `claude -p --resume` to send a follow-up prompt ... and capture the structured response". They also warn the transcript file format is internal and can change in any release. <https://code.claude.com/docs/en/sessions#access-conversations-from-scripts>
- Confirmed in local `claude --help`: `-p`, `-c`, `-r`, `--session-id <uuid>` (choose the id up front), `--fork-session`, `--output-format`, `--input-format stream-json`, `--json-schema`, `--max-budget-usd`, `--permission-mode`, `--permission-prompts none`, `--no-session-persistence`, `--bare`, `--bg`, `--cloud`, `--desktop`, `--remote-control`.
- There is no working-directory flag; the session uses the process cwd (`--add-dir` only grants extra access).
- Unattended runs: a `-p` run starts in Manual mode unless a mode is set, and anything that would prompt is denied unless allowed by `--allowedTools`, a permission mode, or a hook. `--permission-prompts none` makes that explicit. <https://code.claude.com/docs/en/headless#auto-approve-tools>
- `-p` skips the workspace trust dialog and loads the project's hooks and MCP servers, so run it only in trusted folders. `--bare` skips those but never reads the subscription login. <https://code.claude.com/docs/en/headless#start-faster-with-bare-mode>
- Sessions made with `-p` or the SDK are hidden from the interactive picker and from plain `claude --continue`, but resume by id works. <https://code.claude.com/docs/en/sessions#where-the-session-picker-looks>

### C2. Agent SDK (Python)

- `pip install claude-agent-sdk`. The wheel bundles a native Claude Code binary; `cli_path` overrides it. <https://code.claude.com/docs/en/agent-sdk/quickstart>, <https://code.claude.com/docs/en/agent-sdk/python>
- `ClaudeAgentOptions` has `cwd`, `resume`, `continue_conversation`, `fork_session`, `session_id`, `permission_mode`, `setting_sources`, `env`, `max_budget_usd`. `ClaudeSDKClient` keeps one session open across several `query()` calls and has `interrupt()`. `ResultMessage` carries `session_id`, `result`, `is_error`, `total_cost_usd`. <https://code.claude.com/docs/en/agent-sdk/python>
- `list_sessions(directory=...)` and `get_session_messages(session_id, ...)` read stored sessions without starting one, which is a supported alternative to parsing transcript files. <https://code.claude.com/docs/en/agent-sdk/sessions>
- Session files are local: `~/.claude/projects/<encoded-cwd>/<session-id>.jsonl`. <https://code.claude.com/docs/en/agent-sdk/sessions>
- Auth: `ANTHROPIC_API_KEY` and `apiKeyHelper` "apply to the CLI and the surfaces that wrap it, including ... the Agent SDK", and the subscription login is the lowest-precedence default, so the SDK uses whatever the CLI would. <https://code.claude.com/docs/en/authentication#authentication-precedence>
- Policy note: "Unless previously approved, Anthropic does not allow third party developers to offer claude.ai login or rate limits for their products, including agents built on the Claude Agent SDK." This is written about products offered to others; how it applies to a single owner's personal tool is not stated. <https://code.claude.com/docs/en/agent-sdk/overview>

### C3. Sessions open in the desktop app

- Desktop "runs the same underlying engine". CLI and Desktop "each keep their own session list", and the documented handoff is CLI to Desktop: `/desktop`, or `claude --desktop --resume <session-id>` (subscription login, macOS and x64 Windows). <https://code.claude.com/docs/en/desktop#coming-from-the-cli>
- No page documents the reverse (the CLI resuming a Desktop session by id), and none documents an API for another program to send into a live Desktop session. Not verified either way.
- Resuming one session in two processes at once is unsafe: "both write to one transcript. When you resume that session later, messages from one of them can be missing." `--fork-session` avoids that by continuing in a copy. <https://code.claude.com/docs/en/sessions#branch-a-session>
- Inside Desktop, Claude itself can list, read and message the other Code tab sessions, but only those the app runs; that surface is for Claude in the app, not for outside programs. <https://code.claude.com/docs/en/desktop>
- Deep links open a new session with a pre-filled prompt but never send it. <https://code.claude.com/docs/en/deep-links>

### C4. Remote Control and cloud sessions

- Remote Control connects a local session to claude.ai/code and the mobile apps. A Desktop session joins with `/remote-control` or the auto-connect setting. The local process only makes outbound HTTPS and polls. No third-party client or API is documented. <https://code.claude.com/docs/en/remote-control>
- It needs a subscription login: "API keys are not supported", and a `claude setup-token` token cannot establish Remote Control either. <https://code.claude.com/docs/en/authentication#generate-a-long-lived-token>
- `claude remote-control` (server mode) spawns sessions on request, default capacity 32. <https://code.claude.com/docs/en/remote-control>
- Cloud sessions: `claude --cloud "task"` starts one from the current repository's GitHub remote; `claude -p "msg" --cloud <session-id>` queues a follow-up and "exits without waiting for a reply"; `--output-format json` returns `{ok, session_id, url}`. Reading the outcome means claude.ai or `claude --teleport`. Subscription only; usage counts toward plan limits with no separate VM charge. <https://code.claude.com/docs/en/claude-code-on-the-web>

### C5. Pushing a message into a running local session

- Background sessions: `claude --bg "prompt"` returns at once and prints a short id. `claude agents --json` needs no TTY and reports `state`, `status` (busy, waiting, idle), `waitingFor` and the full `sessionId`. `claude logs <id>` prints recent output. `--bg` cannot be combined with `-p`. <https://code.claude.com/docs/en/agent-view>
- Sending a prompt to a still-running background session with `claude --resume <session> "prompt"` works only from a terminal; with piped I/O or `--output-format json` Claude Code "sends nothing and exits with status 1". A stopped session resumes normally. <https://code.claude.com/docs/en/sessions#resume-a-running-background-session>
- Cross-session messaging: Claude in one session sends text to another with `SendMessage`; an idle receiver starts a new turn. Each session binds an inbox socket (Unix socket on Linux and WSL 2, named pipe on native Windows). The docs mention "a script or hook" posting to the socket but describe that for a session's own child processes; the message wire format is not given on the page. "A session inside WSL 2 and a native Windows session on the same computer can't reach each other." The page says a Desktop session "can't show the dialog" for held messages, which implies Desktop sessions receive them. A message "never counts as your consent". <https://code.claude.com/docs/en/cross-session-messaging>
- Channels: a local MCP server declaring `claude/channel` pushes events into a session started with `--channels`; replies come back through the server's own tool. Research preview; custom channels need `--dangerously-load-development-channels`. <https://code.claude.com/docs/en/channels>, <https://code.claude.com/docs/en/channels-reference>

### C6. Cost and authentication

- Signed in with a plan, "the Claude Agent SDK and `claude -p` still draw from your subscription limits" (support article dated 2026-10-30). A change announced for 2026-06-15 was paused, so this rule has moved once already. Max, Ultra and Team plans also include monthly API credits that apply when the SDK or `claude -p` runs with an API key from the linked Console organization. <https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan>
- With `ANTHROPIC_API_KEY` set, `-p` "always" uses the key, which bills the API account instead of the plan. <https://code.claude.com/docs/en/authentication#authentication-precedence>
- `claude setup-token` makes a one-year token for `CLAUDE_CODE_OAUTH_TOKEN`, intended for scripts; plan required. <https://code.claude.com/docs/en/authentication#generate-a-long-lived-token>
- Credentials: `~/.claude/.credentials.json` on Linux and WSL, `%USERPROFILE%\.claude\.credentials.json` on Windows. The WSL CLI and the Windows side are separate logins and separate session stores. <https://code.claude.com/docs/en/authentication#credential-management>

## Detail: Codex

### X1. `codex exec`

- Runs without the TUI; progress goes to stderr, the final message to stdout. `--json` turns stdout into JSONL with `thread.started` (carrying `thread_id`), `turn.started`, `turn.completed` (with `usage`), `turn.failed`, `item.*`, `error`. `-o <file>` writes the last message. <https://learn.chatgpt.com/docs/non-interactive-mode> (redirect target of <https://developers.openai.com/codex/noninteractive>)
- Resume: `codex exec resume <SESSION_ID> "prompt"` or `--last`. Resumed sessions keep their original working directory and sandbox unless overridden. Same source.
- Confirmed in local help: `-C/--cd <DIR>`, `--json`, `-o`, `--output-schema`, `--skip-git-repo-check`, `--ephemeral`, `-s/--sandbox`, `--approve-for-me`; `exec resume [SESSION_ID] [PROMPT]` with `--last` and `--all`, where the id may be a UUID or a thread name.
- Default sandbox is read-only, and it requires a Git repository unless `--skip-git-repo-check` is passed. Same source.

### X2. SDKs

- Python: `pip install openai-codex`, Python 3.10+, stable release, "controls the local Codex app-server over JSON-RPC", ships a pinned Codex CLI runtime. `codex.thread_start()`, `thread.run()`, `codex.thread_resume()`. <https://learn.chatgpt.com/docs/codex-sdk>
- TypeScript: `@openai/codex-sdk`, Node 18+, `startThread()`, `run()`, `resumeThread(threadId)`. Same source.

### X3. App server

- "The interface Codex uses to power rich clients (for example, the Codex VS Code extension)". JSON-RPC over stdio (default), a Unix socket, or WebSocket ("experimental and unsupported"). Methods include `thread/start`, `thread/resume`, `thread/list`, `thread/read`, `thread/loaded/list`, `turn/start`, `turn/steer`, `turn/interrupt`, and `thread/status/changed` notifications. <https://learn.chatgpt.com/docs/app-server>
- `thread/list` reads stored threads from any source; `sourceKinds` values include `cli`, `vscode`, `exec`, `appServer`. So an app-server client can list and resume threads it did not create, provided it shares the same Codex home. Same source.
- Status: "The app-server command is experimental and isn't supported for production workloads." <https://learn.chatgpt.com/docs/mcp-server>
- The docs do not say whether the desktop app exposes its app server to other local clients, or what happens when a second client resumes a thread the app has loaded. Not verified.
- `codex mcp-server` "and the standalone `codex-mcp-server` binary have been removed"; the app server is the replacement and is not MCP. Local `codex mcp --help` confirms only management of external MCP servers remains. <https://learn.chatgpt.com/docs/mcp-server>

### X4. Present in the installed CLI, not found in official docs

From `codex --help` on 0.163.0 only:

- `codex queue --thread <UUID or exact name> --message <TEXT>`: "Queue a message for an existing session".
- `codex agents`: "Browse all agent sessions on the shared local app-server daemon".
- `codex app-server daemon start|stop|restart|...` and `codex app-server proxy` ("Proxy stdio bytes to the running app-server control socket").
- `codex remote-control start|stop|pair`, marked experimental.

Whether `codex queue` can reach a thread the desktop app is running, what it returns, and whether the daemon works across the Windows and WSL boundary could not be verified without messaging a real session.

### X5. Desktop app on Windows and WSL

- The app runs the agent Windows-native in PowerShell by default; a setting switches the agent to WSL 2 after a restart. <https://learn.chatgpt.com/codex/app/windows> (current location of <https://developers.openai.com/codex/app/windows>)
- The app uses `%USERPROFILE%\.codex`. A CLI inside WSL uses the Linux home, "so it doesn't automatically share configuration, cached auth, or session history with the Windows app". To share, sync the two or set `CODEX_HOME=/mnt/c/Users/<windows-user>/.codex` in WSL. Same source.
- The docs recommend keeping projects on the Windows drive; Git "isn't detected for projects opened from `\\wsl$`". Same source.

### X6. Cost and authentication

- Two sign-in methods. With ChatGPT sign-in, usage follows the plan. "When you sign in with an API key, Codex uses standard API pricing instead of included ChatGPT plan credits." <https://learn.chatgpt.com/docs/auth>
- `codex exec` "reuses saved CLI authentication" by default; `CODEX_API_KEY` switches a single run to API billing. <https://learn.chatgpt.com/docs/non-interactive-mode>
- Login is cached in `~/.codex/auth.json` or the OS credential store. "Codex cloud requires signing in with ChatGPT." <https://learn.chatgpt.com/docs/auth>

## Windows and WSL constraints, in one place

- Each side has its own state: Claude under `~/.claude` (WSL) and `%USERPROFILE%\.claude` (Windows); Codex under `~/.codex` and `%USERPROFILE%\.codex`. Ids from one store do not resolve in the other unless the homes are deliberately shared (`CODEX_HOME`, `CLAUDE_CONFIG_DIR`).
- Claude Desktop can run a session inside a WSL 2 distribution, with the Claude Code process and git inside it; opening a `\\wsl.localhost\...` folder reopens it there. Plugins are unavailable in WSL sessions, and `/resume` of a CLI session inside Desktop is not offered there. <https://code.claude.com/docs/en/desktop-wsl>
- Claude cross-session messaging does not cross between WSL 2 and native Windows.
- `claude --desktop` and `/desktop` are documented for macOS and x64 Windows only, so not from a WSL CLI.
- Deep links are rejected for network and UNC `cwd` paths. <https://code.claude.com/docs/en/deep-links>

## Not verified

- Whether `claude -p --resume <id>` accepts the id of a session created by Claude Desktop (local or WSL), and where Desktop WSL sessions store transcripts. The docs imply a shared engine and transcript format but only document the CLI-to-Desktop direction.
- Whether a live Desktop session shows turns appended by another process without a reload.
- The wire format for posting to a Claude session's inbox socket from a program that is not that session's child.
- Whether `codex queue`, or an app-server client, can deliver into a thread that the desktop app has open, and how the app reacts.
- Whether the Codex app-server daemon runs on native Windows (a non-official mirror says the daemon is Unix-only).
- Current plan limits and prices; only the billing rule (plan limits versus API pricing) was checked.
- Claude Code docs were read at code.claude.com and Codex docs at learn.chatgpt.com, where developers.openai.com now redirects. No GitHub source was read.
