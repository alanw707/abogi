# Abogi

A voice-first personal chief of staff built on Microsoft Foundry. Abogi acts on its owner's behalf across mail, calendar, research and code, and speaks up when something needs attention.

**Status:** all eight steps are built. By voice (push-to-talk, hands-free or "Hey Jarvis") or Discord, Abogi reads and changes your calendar, triages and drafts mail, researches with cited reports, briefs you on a schedule, alerts you when something needs you, and looks after your GitHub repositories, handing issues to Copilot's coding agent for pull requests. Every outward step waits for "Abogi, approve".

## Shape

- **Core**: a hand-written agent loop in Python, deployed as a Foundry hosted agent, with voice, approvals, profile and history.
- **Skills**: personal ops, research to cited report, repo upkeep, issue to pull request.
- **Connectors**: MCP servers where a usable one exists, each set up with your own credentials. Google Calendar uses its REST API for now ([ADR 0003](docs/adr/0003-google-calendar-api-before-mcp.md)). Nothing personal lives in this repository.
- **Channels**: a Windows tray voice client, and Discord when you are away.

Abogi works inside a sandbox. Any outward step, such as sending an email or moving a meeting, is held by the core and read back; it runs only when the owner says "Abogi, approve" ([ADR 0004](docs/adr/0004-approvals-enforced-in-code.md)).

The project vocabulary is in [GLOSSARY.md](GLOSSARY.md).

## Build order

1. Core loop over text with a calendar connector
2. Push-to-talk voice
3. Personal ops
4. Proactive behaviour and Discord
5. Research
6. Wake word
7. Repo upkeep
8. Issue to pull request

## Running it

One-time owner setup: `scripts/owner-setup.sh` walks through the Google OAuth client and Foundry tracing. Settings go in a git-ignored `.env`:

| Setting | Meaning |
|---|---|
| `ABOGI_PROJECT_ENDPOINT`, `FOUNDRY_PROJECT_ENDPOINT` | Foundry project endpoint |
| `AZURE_AI_MODEL_DEPLOYMENT_NAME` | Model deployment, such as `gpt-5-mini`; a deployment named `claude-...` (such as `claude-sonnet-5-5`) is called through Claude's Messages API on the same Foundry resource |
| `ABOGI_BACKEND` | `hosted` (Foundry model) or `local` (with `ABOGI_MODEL_BASE_URL`) |
| `ABOGI_REASONING_EFFORT` | `minimal`, `low` (default), `medium`, `high` or `default` |
| `ABOGI_TIMEZONE` | Owner's IANA time zone, such as `America/Los_Angeles` |
| `ABOGI_CALENDAR_API=google` | Read Google Calendar directly (needs a Google sign-in) |
| `ABOGI_GOOGLE_TOKEN_VAULT` | Key Vault URL holding the sign-in for the hosted agent |
| `ABOGI_MAIL_API=google` | Read Gmail, write drafts, and send them after approval (same Google sign-in) |
| `ABOGI_GITHUB_REPOS` | Repositories Abogi looks after (`owner/name, ...`); token in `ABOGI_GITHUB_TOKEN` or Key Vault secret `github-token` |
| `ABOGI_DISCORD_SERVERS` | Discord servers Abogi may read and manage (numeric ids, comma-separated); bot token in `ABOGI_DISCORD_TOKEN` or Key Vault secret `discord-token` |
| `ABOGI_DISCORD_CHANNEL` | Abogi's own private channel (numeric id): briefings, alerts and research reports post there without approval |
| `ABOGI_DISCORD_OWNER_ID` | The owner's numeric Discord user id: the only person Abogi answers on Discord |
| `ABOGI_HUB_GROUP` | The channel group (category) in the server of Abogi's channel whose `ga4-` channels hold the nightly analytics posts (default `Briefings`) |
| `ABOGI_HUB_BRIEF` | The channel in that group where Hermes posts its morning brief (default `morning-briefs`) |
| `ABOGI_NOTION_TOKEN` | Notion connection token for the owner's task database (`scripts/save-secret.sh notion`); the hosted agent reads Key Vault secret `notion-token` from the vault in `ABOGI_NOTION_TOKEN_VAULT` instead |
| `ABOGI_NOTION_TASKS` | The task database's URL, needed only when the connection can see more than one database |
| `ABOGI_HEARTBEAT_URL` | Where the bot checks in every 5 minutes, so the cloud can tell you when it stops; written by `scripts/deploy-watch.sh` |
| `ABOGI_WEB_SEARCH=off` | Turn off web search and research |
| `ABOGI_ALERT_MINUTES` | Alert when a meeting starts within this many minutes (default 10) |
| `ABOGI_ALERT_FROM` | Comma-separated senders whose unread mail is an alert |

Common commands (WSL, repo root):

```bash
uv run pytest -q                                                 # tests
uv run --env-file .env python -m abogi.connectors.google_auth    # Google sign-in (calendar + Gmail); renew weekly in testing mode
uv run --env-file .env python -m abogi.hosting.app               # agent server on :8088
uv run abogi "what's on my calendar tomorrow?"                   # ask the local server
uv run abogi --agent abogi "what's on my calendar tomorrow?"     # ask the hosted agent
scripts/deploy.sh                                                # build, push and deploy a new hosted agent version
```

### Voice (Windows tray, push-to-talk)

Needs `uv` on Windows (`winget install astral-sh.uv`), `ABOGI_TENANT_ID` in `.env`, and `Cognitive Services User` plus `Foundry User` on the Foundry resource. From Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File <repo>\scripts\abogi-tray.ps1   # e.g. \\wsl.localhost\<distro>\home\<you>\projects\abogi
```

The first run prints a code to enter at microsoft.com/devicelogin to sign in to Azure; later runs are silent. Hold F9 (`ABOGI_VOICE_KEY`) and speak, release to send, press again to interrupt. The tray dot is grey idle, blue warming, red listening, amber thinking, green speaking, black offline. For hands-free, right-click the tray dot and tick "Hands-free listening" (or start with `ABOGI_VOICE_MODE=hands-free`): just talk, and F9 only stops Abogi mid-answer. While it is on, everything the microphone hears is streamed to Azure. For a wake word, tick "Wake word ("Hey Jarvis")" (or start with `ABOGI_VOICE_MODE=wake-word`): openWakeWord listens on this computer and nothing is streamed until it hears "Hey Jarvis"; then one question streams, and saying it again interrupts an answer. For your own wake word, train a model with [openWakeWord's Colab notebook](https://colab.research.google.com/drive/1q1oe2zOyZp7UsB3jJiQ1IFn8z5YfjwEb?usp=sharing) and set `ABOGI_WAKE_WORD` to the downloaded `.onnx` file (the file name, such as `hey_abboggy.onnx`, becomes the phrase shown in the tray); see [docs/wake-word.md](docs/wake-word.md). The tray runs on Python 3.14 for this (onnxruntime has no 3.15 wheels yet); the launcher handles it. Abogi also speaks first: the Discord bot raises briefings and alerts (see "Abogi's channel" below) and writes them to an outbox, which the tray reads every 30 seconds. If you used the PC in the last 10 minutes it says a new alert whole, or a briefing's first three lines and "The rest is in Discord."; otherwise it stays quiet, and what was raised while you were away is not read out later. It waits until it is idle, and you can interrupt it like any answer. Optional: `ABOGI_VOICE` (an Azure voice name) and `ABOGI_AGENT_NAME`.

To start the tray at every sign-in, run it by hand once (for the Azure sign-in code), then run `powershell -ExecutionPolicy Bypass -File <repo>\scripts\abogi-tray.ps1 -Install`. That adds a scheduled task, "Abogi Tray", which starts it hidden at sign-in and restarts it 30 seconds after a crash. Quit in the tray menu ends it until the next sign-in. `-Remove` undoes it. Starts and stops are logged in `%LOCALAPPDATA%\abogi\tray.log`.

### Profile and history

Abogi keeps a short profile of facts and preferences (added to every turn) and a history of the steps it ran after approval, or ran alone because only you could see them, as Key Vault secrets `abogi-profile` and `abogi-history` (or under `~/.config/abogi` without a vault), never in this repository. Edit the profile with `uv run --env-file .env python -m abogi.profile show|add|edit|history`. For Abogi to save "remember that..." and its history itself, the hosted agent's identity needs `Key Vault Secrets Officer` on that vault.

### Lessons (what Abogi learns from corrections)

When you correct Abogi it does it your way at once. It keeps the correction as a lesson only when you say "from now on", "always", "never" or "remember that", or when you correct the same thing twice and say yes to "Should I do that every time?". Lessons are grouped by job (general, briefing, mail, calendar, research, projects, discord, github, errands) in the Key Vault secret `abogi-lessons` (or a file, like the profile). General lessons ride on every turn and briefing lessons on the briefing; the others are read when Abogi does that job. A lesson can never loosen an approval or a limit: "stop asking me to approve" is refused.

Ask "what have you learned?" (or for one job) and "what do you know about me?". "Forget that" removes the last lesson or profile line Abogi saved; "forget the one about" a topic removes that one, or asks which when several match. The first briefing of each week says how many lessons were added in the last seven days. Key Vault keeps earlier versions, so a removal can be undone by hand.

### Notebook (projects and people)

Abogi keeps a notebook of your projects (folder, machine, Discord channel, analytics channel, repository, site, client, Notion page, active or inactive) and the people you work with, as Key Vault secrets `abogi-notebook-projects` and `abogi-notebook-people` (or files, like the profile). It is not added to every turn: Abogi looks an entry up by any of its names, close spellings included, so "show me the entry for the shop" and "list my projects" work by voice or in Discord. When you tell it something ("the shop's site is now example.com"), it changes that field without asking, says the old and new value, and records it in the history as "ran alone"; deleting an entry waits for "Abogi, approve".

To start it, draft one entry per folder in `~/projects` on this machine (`ABOGI_PROJECTS_DIR` moves it; git worktrees are skipped), correct the draft, and confirm it:

```bash
uv run --env-file .env python -m abogi.notebook draft     # writes history/notebook-draft.md (git-ignored)
uv run --env-file .env python -m abogi.notebook confirm   # saves it
uv run --env-file .env python -m abogi.notebook show|edit [projects|people]
```

The draft fills the repository from `git remote`, the Discord and `ga4-` channels by the folder's name in the server of Abogi's channel (needs `ABOGI_DISCORD_TOKEN` and `ABOGI_DISCORD_CHANNEL`), and the site from the GitHub repository's website field (when `gh` is signed in); anything else is left for you. A project untouched for 90 days, or whose channel is in an archive category, is drafted inactive. Run `draft` again later: it keeps your edits, fills only missing fields, and lists proposed status changes at the top.

### Project report

Ask how a project is going ("how's the shop?", "where does the studio stand?") and Abogi finds it in the notebook by any of its names, saying which project it took when the name was misheard. The report gives the latest coding session for the project's folder, the last 5 messages in its Discord channel, its open Notion tasks (those tagged with any of the project's names), and an analytics line only when yesterday's post is missing or under half the 7-day average. It ends with "Next:" when one task is in progress or the last session stopped on your request, and starts nothing. By voice Abogi says two or three sentences and posts the full report in its own channel.

Tag Abogi in a project's channel and it also reads that channel's last 20 messages and finds the project from the channel's name in the notebook, so "carry on with this" works there. It posts only its reply.

### Errands (work Abogi does on the home machine)

Tell Abogi to work on something ("work on the shop: add a test for the price list") and it starts a Claude Code session of its own on the home machine. The session works in a separate copy of the project (`~/projects/.errands/`, made with `git clone --local`) on a branch `abogi/<job>`, so your own folder and any running service are never touched. It reads, edits, runs tests and commits alone; it cannot push (the copy's push address is dead and push, GitHub, network and publishing commands are denied), and it uses your Claude plan login, never an API key.

Each errand gets a thread under Abogi's channel. Questions appear there (and are spoken by the tray when you are at the PC); answer in the thread or say "carry on". When it is done it reports what changed and which tests passed. "Open the pull request" pushes the branch and opens a pull request after "Abogi, approve"; in the thread that step waits a day. "Stop work on" stops at once and keeps the branch; "drop it" removes the copy. One errand per project, two at a time, 30 minutes a run; if your own session in that folder was active in the last 15 minutes, Abogi asks first. "What are you working on?" lists them, and the 07:00 briefing names any waiting on you. A merged branch's copy is removed the next day; one unmerged for two weeks is named once.

Errands run in the Discord bot (it must share the Profile's store with the hosted agent: set `ABOGI_PROFILE_VAULT` in `.env`). Projects need a `Folder` in the notebook and `Machine: home` (the default). `ABOGI_ERRANDS=off` turns them off.

A project on the laptop (`Machine: laptop` and a `Discord` channel in its entry) gets its errand through Hermes instead: Abogi reads back "Post to Hermes in #channel: ..." and posts it after "Abogi, approve", then reports Hermes's reply in your channel (waiting on you if it ends in a question, done otherwise, stopped after two hours without one). "Carry on" posts your answer the same way. Set `ABOGI_HERMES_ID` to Hermes's Discord user id so its replies can be told apart. For a project on both machines, name the machine for one errand ("on the laptop, update the readme"): the laptop goes to Hermes in the project's `Discord` channel, held for "Abogi, approve" like any Hermes errand, and "home" runs it here; the notebook's `Machine` stays the default.

### Handoffs between projects

When one project's work ends in a handoff document for another (plans written in one project, made in another), Abogi can carry the handoff. Give the first project's notebook entry `Handoff: <folder>` (where its `HANDOFF*.md` documents appear, in the folder or a folder per release) and `Hands to: <project>`. When a new document appears, Abogi asks in your channel and through the tray whether to start the next stage; say "start it" and it starts an errand in the receiving project with the document as its first message. It never starts one unasked.

On the receiving project, `Tool: codex` runs the stage in Codex (sandboxed to the folder, no network, your plan login) and `Workspace: in place` works in the project's own folder rather than a copy, for projects whose assets are not in git; such a stage commits there for you to push. The stage keeps a `STATUS.md` in the release's folder (`Stage:`, `Next gate:`, `Gate date:`, `Done:`), stops at each gate the handoff lists, and never sets a spend cap. The briefing and the board name each gate with the days left, and say when a gate's date passed with no change.

### The board

A pinned message at the top of Abogi's channel, edited in place: what waits on you (steps held for "Abogi, approve" and errand questions, with links to their threads), the errands, today's alerts, and Notion tasks due today or overdue. It is edited only when something changed, at most once a minute, pings no one, and goes up only while the channel is private. If you delete it, a new one is pinned. It reads held steps from the Profile's store, so it needs the same shared store as errands. `ABOGI_BOARD=off` turns it off.

### Notion tasks

Abogi reads your Notion task database and lists open tasks ("what's due this week?", "what am I waiting on?", "tasks tagged shop"), and adds one when you ask ("add a task to send the quote by Friday"), after "Abogi, approve". It never edits or closes a task. The morning briefing ends with one Notion line: overdue and due-today tasks and how many wait on others.

To connect it, create an internal connection at notion.so/profile/integrations with Read content and Insert content, copy its token, and run `scripts/save-secret.sh notion` in WSL (it saves `ABOGI_NOTION_TOKEN` to `.env` and the Key Vault secret `notion-token`). Then share only the task database with it: open the database, `•••` > Connections > Add connections. Fields are found by type (the title, the first status property or a select named Status, the first multi-select as tags, the first date as the due date), so your column names do not matter. Something you are owed is a task whose status contains "waiting" or that is tagged "Waiting on". For the hosted agent, set `ABOGI_NOTION_TOKEN_VAULT` and redeploy; restart the Discord bot for the briefing line.

### Coding sessions (read-only)

Abogi can tell you what your Claude Code and Codex sessions on your computer are working on. The hosted agent cannot reach your computer, so your computer reports to it: with `ABOGI_SESSIONS=on` in `.env`, the tray saves a short digest every five minutes as the Key Vault secret `abogi-sessions`, and the agent reads it. The digest holds the 12 most recent sessions from the last two weeks: the tool, the folder name, the title, when it was last active, your last request and the last reply, each cut short, with anything shaped like a key or token removed. Abogi cannot start, steer or change a session.

- See what would be shared, without sharing it: `uv run --env-file .env python -m abogi.sessions preview`
- Share once by hand, see what Abogi can read, or remove it: `... python -m abogi.sessions share|show|clear`
- Sessions kept elsewhere (such as the WSL home, from Windows): list the folders in `ABOGI_SESSION_DIRS`, separated by `;`.

### Discord (when away)

`scripts/abogi-discord.sh` (`uv run --extra discord --env-file .env python -m abogi.channels.discord`) answers `ABOGI_DISCORD_OWNER_ID` only: in a direct message, in Abogi's channel (below) without a tag, or when that account tags the bot in another server channel (the reply is visible to whoever can read that channel). It uses a bot token in `ABOGI_DISCORD_TOKEN` (enable the Message Content intent). Approvals work the same way: type "Abogi, approve" (with the tag, outside Abogi's channel).

#### Abogi's channel: briefings and alerts

With `ABOGI_DISCORD_CHANNEL` set, the bot is the one process that does unasked work. It gives a briefing at each time in `ABOGI_BRIEFING_TIMES` (such as `07:00,17:45`; 07:00 when empty, none when `off`), once a day each, and checks alerts every `ABOGI_ALERT_EVERY` seconds (default 300, none when 0; the check runs in code, not the model). It posts both in Abogi's channel. Posts there run without approval while only you and the bot can read the channel ([ADR 0005](docs/adr/0005-private-steps-run-alone.md)); the bot checks that before every post and records each one in the history as "ran alone". If anyone else can read the channel, posts go to your direct messages instead, with one note saying why, until it is private again. From 22:00 to 07:00 alerts are held and listed at the end of the next briefing. Research reports are posted there too. Without `ABOGI_DISCORD_CHANNEL` the bot only answers you, and says so in its log.

One-time setup:

1. In your server, create a text channel for Abogi (in the briefings group, say).
2. In its permissions, deny View Channel to `@everyone`, and allow it for the bot (by the bot's member or its own role). No other role or member may see it, and no role other than the bot's may be an Administrator. You must be the server's owner.
3. Copy the channel's id (Developer Mode, right-click, Copy Channel ID) into `.env` as `ABOGI_DISCORD_CHANNEL`.
4. Redeploy the hosted agent (`scripts/deploy.sh`), so it can post there too.
5. Restart the bot: stop it in WSL (`pkill -f abogi.channels.discord`) and the scheduled task starts it again.

The bot also reads the hub's briefings group (`ABOGI_HUB_GROUP`, in the same server). Each briefing opens with whether Hermes's morning brief came in (`ABOGI_HUB_BRIEF`) and ends with "Sites yesterday": one line per `ga4-` channel, with yesterday's sessions and users against the 7-day average, written by code from the posts' `Sessions: N | Users: N | New: N` line. Three more alerts join the others: a site below half its 7-day average (only when that average is at least 20 sessions a day), an analytics post an hour past its usual time (the middle of its last 7), and Hermes's brief not in by 06:00. A post that does not match counts as not arrived. If the hub cannot be read, the briefing goes out without it and the log says why. The bot needs View Channel and Read Message History in that group.

The bot appends each briefing and alert to an outbox (`history/outbox.jsonl` in this checkout, git-ignored; `ABOGI_OUTBOX` moves it), which the voice tray reads.

#### Knowing when the bot has stopped

If the bot stops, briefings and alerts stop with it, and it cannot say so. A small Azure Function notices instead. The bot checks in with it every 5 minutes. After 15 minutes without a check-in, the function sends you one Discord direct message saying when the bot was last seen, even at night, and one more when it is back. To set it up, put an existing resource group in `.env` as `ABOGI_WATCH_GROUP` and run `scripts/deploy-watch.sh` in WSL (after `az login`). It needs the bot token in Key Vault (`scripts/save-secret.sh discord-vault`). It creates a storage account and a Flex Consumption function app, which stay within the free monthly allowance apart from a few cents of storage. It writes `ABOGI_HEARTBEAT_URL` into `.env`; then restart the bot. Run the script again after changing `cloud/watch` or `src/abogi/watch.py`.

To keep it running on a Windows PC that stays on, run `powershell -ExecutionPolicy Bypass -File scripts\abogi-discord.ps1 -Install` once. That adds a scheduled task, "Abogi Discord", which starts the bot at every sign-in, restarts it 30 seconds after it stops, checks every 5 minutes that it is still running, and logs to `%LOCALAPPDATA%\abogi\discord.log`. `-Remove` undoes it. Two bots would both answer, so `scripts/abogi-discord.sh` stops any copy already running before it starts.

### Discord servers (read and manage)

Separate from the direct-message channel above: with `ABOGI_DISCORD_SERVERS` set, Abogi can list a server's channels and read their latest messages by voice or DM. After "Abogi, approve" it can post, create, rename or delete a channel, and delete a message.

- It acts as the bot, so each server decides what is allowed. Reading needs View Channels and Read Message History; posting needs Send Messages; channel changes need Manage Channels; deleting others' messages needs Manage Messages.
- The hosted agent reads the bot token from Key Vault: `scripts/save-secret.sh discord` saves a new token to both places, and `scripts/save-secret.sh discord-vault` copies the one already in `.env`.
- Posts never ping `@everyone` or a role.

If Azure sign-in times out, an old `az` in `~/.local/bin` is shadowing `/usr/bin/az`; put `/usr/bin` first on `PATH`.

## Licence

MIT
