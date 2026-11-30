# Starting and steering coding sessions

Type: research
Status: resolved

## Question

What supported ways exist for an outside program to start, resume, send a message to, and read the result of (a) a Claude Code session and (b) an OpenAI Codex session, on a Windows PC whose projects live in WSL? Cover the command-line non-interactive modes, the Claude Agent SDK, remote control of desktop-app sessions, and Codex's equivalents. Say for each whether it can reach a session already open in the desktop app or only one it started itself.

## Answer

Both tools give an outside program a documented loop for sessions the program starts itself: start in a folder, capture an id, resume by id with a new message, read a JSON result (`claude -p --output-format json` with `--resume`, or the Agent SDK; `codex exec --json` with `codex exec resume`, or the Codex Python SDK). All work with the subscription login and draw on plan limits, as long as no API key is in the environment. Neither vendor documents a way for an outside program to type into a session that is live in the desktop app; resuming a stored session by id while the app also has it open can lose messages. Windows and WSL keep separate session stores and logins, so which side Abogi runs on decides which sessions it can see. The dependable design is sessions Abogi owns, or resume-by-id when the app is idle.

Detail and sources: [research/04-starting-and-steering-coding-sessions.md](../research/04-starting-and-steering-coding-sessions.md)
