# Steps that run without approval

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 08, 10, 11

## Question

ADR 0004 holds every outward step for 'Abogi, approve'. Across the steps the earlier tickets propose, is there a class that may run alone (for example posting in the owner's own private channel, or sending a message to the owner's own coding session)? "Starting work on a project by name" already lets an errand read, edit, test and commit on its own branch without approval, because none of that is an outward step: say whether that line holds, and whether a push to the errand's own branch may join the class. What evaluations must pass before a step joins that class, and how is the class enforced in code?

## Answer

Resolved 2026-12-02 with the owner. The rule for the core is recorded in [ADR 0005](../../../docs/adr/0005-private-steps-run-alone.md).

**The decision.** Two kinds of step run without approval in this phase, and neither is an outward step:

- **An errand's own work.** Reading, editing, running tests and committing on its own branch in its own working copy. The line from "Starting work on a project by name" holds: none of it leaves the home machine, and the branch can be dropped.
- **Steps only the owner can see.** Posting in Abogi's own private channel and its errand threads, editing the board, and creating or archiving those threads. The glossary defines an outward step as one visible to someone else ([GLOSSARY.md](../../../GLOSSARY.md)), so these never were.

Every step someone else can see stays approved, including adding a Notion task, a message to Hermes, and a calendar block with no guests.

**Pushing.** A push to the errand's branch does not run alone: it publishes code, Abogi's own repository is public, and a client's repository may have the client as a collaborator. Push and pull request become **one** step with one read-back ("push branch X and open a pull request to main in Y"), so the owner approves once.

**Bundles.** A bundle is one tool with one read-back, fixed in code. The model never combines steps of its own choosing, so one approval still covers exactly what was read back.

**How an outward step may join later.** Not in this phase. The bar for a later step:

1. at least 20 evaluation cases, including emails or pages that try to trigger it, with none running the wrong step;
2. then two weeks in which Abogi records "would have run this alone" and the owner reviews the list.

How the cases are written stays in the map's "Evaluations" fog.

**Enforcement.**

- A tool may give the core a check on its arguments in place of the plain yes-or-no "outward". For example, `post_to_discord` is outward unless its channel is on the private list. A tool with no check is outward.
- The private list is Abogi's own channel and its threads, set in configuration. The model's judgement and lessons never decide it ("Learning from mistakes": a lesson never loosens an approval).
- The bot checks the channel's permissions when it starts and before each step that runs alone. If anyone besides the owner and the bot can read the channel, every post there is held for approval again, and Abogi tells the owner once why.
- Steps that run alone are written to the History, marked "ran alone".

**Waiting.** In an errand thread a held step waits up to 24 hours, and the board lists it. In the main channel and by voice it waits 10 minutes, as today. A restart loses a held step safely, as today; "carry on" makes the errand read it back again.

**Approving.** The phrase stays the only approval, by voice and in text. A ✅ reaction on the read-back may be revisited after the threads slice is built, since a reaction is tied to the exact message read back.

**Changed elsewhere by this answer.** ADR 0005 adds to [ADR 0004](../../../docs/adr/0004-approvals-enforced-in-code.md). The map's "Evaluations" fog now has a bar the cases must meet.

**Candidate slices this produces** (for "Rank the slices and choose the first"): a check on arguments in the core, with the private list and the permission check; push and pull request as one step; the 24-hour wait in errand threads; "ran alone" in the History.

**Not checked**: that the Discord API reports who can read a channel reliably enough to check before each step (roles, server owner and administrator rights all grant access); that the board and thread edits stay within Discord's rate limits when checked each time; how the hosted agent and the bot share a held step that waits 24 hours, since held steps live in memory today.
