# The mix-set handoff

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 04, 05, 10

## Question

The owner says 'let us plan the next mix set'. Today they plan tracks and write music prompts in a Claude session, then copy the path of a handoff document by hand into a long-running Codex session that makes the videos. Which steps does Abogi carry, where does the owner still decide, how does Abogi know a stage is finished or has failed, and is a multi-stage job like this one errand or one errand per stage? ("Starting work on a project by name" defined an errand as one session Abogi owns, on its own branch, limited to 30 minutes before it reports; a stage that runs in the owner's long-running session fits none of that.)

## Answer

Resolved 2026-12-01 with the owner.

**What was found first.** The flow already has a convention. The planning project keeps one folder per release, and its session ends by writing a handoff document there: what is done and approved, what the video side may start alone, what needs the owner first (visual approval before a full render, a spend cap before paid generation, authorisation to publish), the release slot and the dates worked back from it. Both sides keep a status file per release. The document is written for a reader with no prior context.

**What Abogi carries, and what stays the owner's.**

- **Planning stays the owner's.** "Let us plan the next mix set" gets a report (the next release slot, where the last release stands, any direction already written down) and the planning folder. The owner plans in their own session: it is hours of back-and-forth and listening, and relaying it by voice would be slower.
- **Abogi carries the handoff.** It watches the place where the planning project leaves handoff documents. When a new one appears it asks whether to start the video work, and starts on the owner's yes. It never starts unasked: a document can appear before the owner considers it final.
- **Abogi carries the checking**: each release's gates and deadlines.

**How the video stage runs.**

- **A new session per release**, started by Abogi in Codex on the home machine with the handoff document as its first message. No supported way exists to type into a session that is live in a desktop app ("Starting and steering coding sessions"), so the owner's months-long session finishes the releases already in it and takes no new ones.
- **In the receiving project's real folder**, not a separate working copy: the assets and the renderer are there and git does not track them. The stage commits its record and scripts as it goes, and never deletes or overwrites a file under another release's folder.
- **The owner may open the session.** Abogi gives the command that resumes it in a terminal, and holds its own messages while the session was active in the last 15 minutes. Only one of them talks to it at a time, since resuming one session from two places can lose messages. A session Abogi starts from WSL is not in the Windows desktop app's list.
- **Limits.** A video stage counts as one of the two errands allowed at once. Only one full render runs at a time; a second release may do preproduction meanwhile, and Abogi says when a render has to wait.

**Where the owner decides.**

- The gates are taken from each handoff document's own "needs the owner first" list, never guessed.
- Abogi never confirms or raises a spend cap. The owner states the number.
- Publishing is an outward step, read back for "Abogi, approve" ([ADR 0004](../../../docs/adr/0004-approvals-enforced-in-code.md)).
- Images to approve are given as file paths for the owner to open on the PC; Abogi cannot send images in Discord yet.

**How Abogi knows where a release stands.** From the status files the sessions write, never from the transcript ("Following one very long session" showed the transcript cannot tell a question from a finish).

- **Finished**: the record says so.
- **Failed**: a session Abogi owns returns an error, or the record has not moved by a date the handoff names.
- **No record**: Abogi says it cannot tell.

The 07:00 briefing names any release whose next gate is the owner's, with the days left before the date that gate protects.

**The model.** A multi-stage job is one errand per stage, joined by a **handoff** (see [GLOSSARY.md](../../../GLOSSARY.md)). There is no word for the whole chain in Abogi's language; a project keeps its own word for it. A stage like this reports at its gates, not after 30 minutes of work, because a render of many hours is not many hours of work to check on. The mechanism is general: a project's Notebook entry may record where its handoff documents appear and which project receives them, and nothing about music or video is written into Abogi.

**Changed elsewhere by this answer.** "What the notebook holds" gains the two optional facts on a project entry. The map's "Hands without an API" fog notes that this ticket needed no browser or desktop control.

**Candidate slices this produces** (for "Rank the slices and choose the first"): the handoff watcher that offers to start the next stage; stage errands that run in the project's folder and report at gates; release gates and deadlines in the briefing; images in Discord.

**Not checked**: that a new Codex session given only the handoff document does the video work as well as the long session with its months of context; that every handoff document and status file follows one shape a program can read; what a days-long Codex session costs against the owner's plan limits; how one render at a time is enforced when the owner's own session also renders.
