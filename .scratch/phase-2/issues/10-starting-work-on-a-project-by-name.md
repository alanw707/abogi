# Starting work on a project by name

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 04, 07

## Question

The owner says, by voice or in Discord, that they want to work on a named project. What should happen next: Abogi reports where things stand, opens or resumes a coding session in the right folder, posts in the project's channel, or asks one question? What is the least it must do for this to beat the owner going to the Discord channel directly, as they do today?

## Answer

Resolved 2026-11-30 with the owner.

**The decision.** Naming a project does not only report and point. Abogi finds the project, says where it stands, and starts working on it in a session it owns when there is a clear place to resume. It returns to the owner only for input or for an approval. Work handed over this way is an **errand** (see [GLOSSARY.md](../../../GLOSSARY.md)).

**Finding the project.** Abogi looks the name up in the Notebook. Several folders of one project count as one project. It asks one question only when two different projects match; with one match it says the name it took, so a mishearing is caught at once.

**The report.** Two or three spoken sentences, with the full version in Abogi's own channel:

- the project's last coding session: when it was active and the owner's last request;
- the last few messages in the project's Discord channel;
- the open Notion tasks for the project;
- a line about its analytics only when the numbers are unusual.

**Start or ask.** Abogi says what it is about to work on and starts when there is a clear resume point; otherwise it asks. A clear resume point is one of:

- the owner's phrase names the job;
- exactly one Notion task for the project is in progress;
- the project's latest session was cut off: it ends on a request from the owner with no reply after it.

"The last reply looks unfinished" is not a resume point: "Following one very long session" showed that judgement to be unreliable.

**How an errand runs.**

- **Where.** A session Abogi starts on the home machine, in Claude by default or in the tool the project's Notebook entry names. It works on a new branch in a separate working copy (a git worktree), so it never disturbs the folder the owner or a running service uses.
- **Alone.** Read, edit, run tests and commit on that branch.
- **Never alone.** Push, open a pull request, deploy, touch a live site or database, or spend money. Each is an outward step, read back for "Abogi, approve" ([ADR 0004](../../../docs/adr/0004-approvals-enforced-in-code.md)).
- **Questions.** Posted in Abogi's own channel and spoken by the tray when the owner is at the PC. The owner answers by voice or in Discord and Abogi resumes the session with the answer. During quiet hours the question is held until the 07:00 briefing and the session waits.
- **Limits.** One errand per project and two at a time. An errand stops and reports after 30 minutes of work or when it finishes; "carry on" continues it.
- **The owner's own session.** If the owner's session in that project was active in the last 15 minutes, Abogi asks before starting a second one.
- **Finishing.** A short spoken line and a post: what changed, the branch, whether tests passed, what it could not do. It offers the pull request as the next outward step. It adds to the project's Notebook entry only a fact it learned, and says so.
- **Stopping.** "Abogi, stop work on" the project stops the session at once. The branch and its commits are kept and Abogi says where they are.
- **Failure.** When the session errors, the plan limit is reached or the Discord bot process restarts, the errand is marked stopped and the owner is told once, with the reason. Abogi does not retry on its own; "carry on" resumes the same session.
- **The errand list.** Abogi keeps a short list of errands (project, job, branch, state) that survives a restart. The states are working, waiting on the owner, stopped and done. "What are you working on?" answers from it, and the 07:00 briefing names any errand waiting on the owner.
- **Clearing up.** A working copy is removed when its branch is merged or the owner says to drop it. One that is unmerged after 14 days is named once in the briefing and never deleted without the owner's word.

**Edges.**

- **No repository.** A project folder that is not a git repository gets the report and no errand, and Abogi says why: there would be no separate copy and no way to undo.
- **A project on the laptop.** Hermes does the work. The errand is a message to Hermes in the project's channel, posted after approval; Abogi then watches that channel and reports the reply. It is on the same list with the same states; the limits on sessions do not apply.

**Not done.** Abogi opens no desktop app and no channel on the PC: it says the folder, the last session's title and a link to the channel. It posts no "started work" note in the project's channel, which would be an outward step that no reader needs and that Hermes might react to.

**Changed elsewhere by this answer.** "The mix-set handoff" now asks whether a multi-stage job is one errand or several. "Steps that run without approval" notes what an errand already does alone. The map's "Hands without an API" fog records that this ticket did not need it.

**Candidate slices this produces** (for "Rank the slices and choose the first"): the project report by name; errands in a session Abogi owns on the home machine, with the errand list; errands through Hermes for projects on the laptop; errands waiting on the owner in the briefing.

**Not checked**: that the owner's Notion tasks carry a project and an "in progress" status; that a cut-off session can be told apart from a finished one in both tools' transcripts; what two sessions at once cost against the owner's plan limits; that every project folder with a repository can take a second working copy (some builds need files that git does not track).
