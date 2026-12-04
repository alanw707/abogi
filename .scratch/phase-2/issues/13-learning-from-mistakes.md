# Learning from mistakes

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 07

## Question

The owner expects mistakes and wants Abogi to improve as it goes. When the owner corrects Abogi, where does the correction go (Profile, Notebook, a skill's instructions, an evaluation case), who may write it, and how does the owner see and undo what Abogi has learned?

## Answer

Resolved 2026-12-02 with the owner.

**The decision.** A correction goes to one of four homes, by what it is about:

1. **The owner**: a fact or preference goes to the Profile, as today.
2. **A person or project**: its Notebook entry.
3. **How to do a job**: a **lesson** (see [GLOSSARY.md](../../../GLOSSARY.md)), for example "leave markets out of my briefing".
4. **A fault only code can fix**: an issue on Abogi's own repository. Opening it is an outward step, read back for "Abogi, approve" ([ADR 0004](../../../docs/adr/0004-approvals-enforced-in-code.md)). The repository is public, so the issue describes the fault in general terms with no owner data. Abogi tells the owner it cannot fix this one by remembering.

Abogi chooses the home and says where it put the correction. It never saves one thing in two places. The owner moves it with one sentence.

**The lessons record.** A third Markdown document in the same store as the Profile, grouped by job (briefing, errands, mail and so on). Each line holds the rule, the date, and a few words on the mistake behind it. It is not added to every turn: only the section for the job at hand is read.

**When a lesson is written.**

- Every correction is applied at once, whether or not it is saved.
- It becomes a lesson only when the owner says so ("from now on", "always", "never", "remember that"), or gives the same correction a second time and answers yes to "Should I do that every time?". Whether two corrections are the same is Abogi's judgement, not a word match, so it sometimes asks when it need not.
- After an errand fails, Abogi may propose a lesson. It saves it only on the owner's yes.
- Abogi says so each time it saves one ("Noted for briefings: ...").
- A lesson can never loosen an approval or a limit. "Stop asking me to approve" is refused and pointed at "Steps that run without approval".

**Seeing and undoing.**

- "What have you learned?" lists the lessons, for one job if the owner names it.
- "Forget that" removes the last one. "Forget the one about" a topic removes that one after reading it back.
- Both commands also work on Profile lines. Today Abogi can add a Profile line but not remove one.
- A new lesson replaces one it contradicts, and Abogi names the line it replaced.
- Each job's section holds at most 20 lessons. At the limit Abogi asks which to drop and never drops one itself.
- The store keeps every earlier version, so a bad clean-up can be undone.
- The first briefing of each week says how many lessons were added in the last week, and reads them if asked. There are no other reminders.

**Errands.** A coding session Abogi starts cannot see the lessons record, so there are two routes:

- A rule about one project's code goes into that project's own instructions file for coding agents, as a commit on the errand's branch, reviewed with the rest of the work.
- A rule about errands in general ("always run the tests before reporting") stays a lesson. Abogi puts the errand lessons into the opening message of each session it starts.

**Evaluation material.** Each correction is also saved privately, outside the repository, as a raw case: what the owner asked, what Abogi did, what was right. Turning these into evaluations that run stays in the map's "Evaluations" fog.

**Changed elsewhere by this answer.** The map's "Evaluations" fog notes that corrections are kept as raw cases.

**Candidate slices this produces** (for "Rank the slices and choose the first"): the lessons record, read by job; saving a lesson from a correction, with the second-time question; listing and forgetting lessons and Profile lines; errand lessons in a session's opening message, and project rules in the project's instructions file; opening an issue on Abogi's own repository; saving corrections as raw evaluation cases.

**Not checked**: how the hosted agent knows which job a turn belongs to, so it can read the right section; that Abogi can reliably notice the same correction a second time across conversations; that every project has an instructions file its coding agent reads; whether 20 lessons per job is too few or too many in practice.
