# Abogi

Abogi is a voice-first personal chief of staff: an agent that acts on its owner's behalf across mail, calendar, research and code, and speaks up when something needs attention. Built on Microsoft Foundry; open source, with nothing personal in the repository.

## Language

### People

**Owner**:
The one person a running instance serves and acts for.
_Avoid_: User, account, customer

**Profile**:
The owner-readable, owner-editable record of facts and preferences about the owner, kept outside the repository.
_Avoid_: Memory, settings, persona

**History**:
The searchable record of past conversations and actions taken for the owner.
_Avoid_: Memory, logs

**Notebook**:
The owner-readable, owner-editable record of the people and projects the chief of staff keeps track of for the owner, kept outside the repository.
_Avoid_: Memory, knowledge base, CRM

**Lesson**:
A standing rule for how to do a job, learned from the owner's correction and kept where the owner can read and remove it.
_Avoid_: Memory, rule, feedback

**Task**:
Something still owed, by the owner or to the owner, kept in the owner's own task list rather than in the notebook.
_Avoid_: Open loop, to-do, follow-up

### Structure

**Core**:
The part every instance shares: the agent loop, voice, approvals, profile and history.
_Avoid_: Harness, engine, framework

**Skill**:
One job the chief of staff can do for the owner, built on one or more connectors.
_Avoid_: Plugin, feature, agent, tool

**Connector**:
Access to one external system using the owner's own credentials; it knows nothing about jobs.
_Avoid_: Plugin, integration, tool

**Channel**:
A way the chief of staff and the owner reach each other: the desktop voice client, or a remote messaging connector.
_Avoid_: Client, front end, interface

**Hub**:
The owner's Discord server, where projects are run and other agents post.
_Avoid_: Server, workspace, guild

**Board**:
The one message, kept current in the chief of staff's own channel in the hub, that shows what waits on the owner and what is under way.
_Avoid_: Dashboard, status page, pinned post

**Home machine**:
The owner's machine that stays on and runs the work the chief of staff starts unasked.
_Avoid_: Server, host, always-on PC

### Behaviour

**Outward step**:
Any action whose effect leaves the sandbox and is visible to someone else, such as sending a message or opening a pull request.
_Avoid_: Side effect, write, external action

**Approval**:
The owner's explicit go-ahead for one outward step: the phrase "Abogi, approve", spoken or typed, on the turn right after the step is read back. Enforced by the core, not the model ([ADR 0004](docs/adr/0004-approvals-enforced-in-code.md)).
_Avoid_: Confirmation, permission, consent

**Read-back**:
The one sentence describing an outward step that the owner hears before approving it, built from the real data (the event's title and time, the email's recipients and subject).
_Avoid_: Summary, preview

**Briefing**:
A scheduled summary of what matters to the owner, posted in the chief of staff's own channel and spoken by the voice tray when the owner is at the PC.
_Avoid_: Digest, report, summary

**Alert**:
An unscheduled interruption raised because an event crossed the owner's urgency setting.
_Avoid_: Notification, ping

**Preparation**:
Work the chief of staff starts unasked that stays inside the sandbox until the owner approves an outward step.
_Avoid_: Background task, autonomous work

**Errand**:
A job the owner hands over that the chief of staff carries out on its own, returning only for input or for approval of an outward step.
_Avoid_: Background task, agent run, job

**Handoff**:
A document one errand leaves that the next errand starts from, written for a reader with no earlier context.
_Avoid_: Brief, ticket, pipeline

**Outbox**:
The file on the home machine where the process doing unasked work leaves each briefing and alert for the voice tray to speak.
_Avoid_: Queue, inbox, feed

**Quiet hours**:
The period in which alerts are held and delivered at the next briefing.
_Avoid_: Do not disturb, mute
