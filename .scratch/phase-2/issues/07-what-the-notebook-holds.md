# What the notebook holds

Type: grilling
Status: resolved
Assignee: Alan Wang

## Question

What kinds of entry does the Notebook hold (person, project, commitment, open loop), and what must a project entry record for Abogi to find the project without being told: its folder and machine, its Discord channel, its repository, its site, its usual coding sessions? Where is the Notebook stored, how does the owner read and correct it, and when is an entry forgotten?

## Answer

Resolved 2026-11-29 with the owner.

**Kinds.** The Notebook holds two kinds of entry: **people** and **projects**. What is owed, by the owner or to the owner, is a task in the owner's Notion, not a Notebook entry. "Open loop" leaves the glossary ([GLOSSARY.md](../../../GLOSSARY.md)).

**A project entry records:**

- the names the owner says for it, since voice mishears short names more often than a folder name differs;
- its folder and machine, or "laptop, through Hermes" for projects that live on the laptop and are run from their Discord channel;
- its Discord channel, and its analytics channel if it has one;
- its repository;
- its live site;
- its client, as a link to a person entry;
- its Notion page, if it has one;
- where its handoff documents appear and which project receives them, if it hands work on (added by "The mix-set handoff").

Coding sessions are not stored. Abogi finds a project's sessions by matching a session's folder against the entry's folder.

**How entries arrive.** Abogi drafts one project entry per folder in `~/projects` on the home machine, matched to its Discord channel and repository by name, and the owner confirms the list once. After that, Abogi adds or changes entries as it learns, and tells the owner each time. It never changes an entry silently.

**Reading and correcting.** The owner corrects an entry by telling Abogi, by voice or in Discord. An `edit` command, like the Profile's, is for bigger clean-ups. Whether a page shows the Notebook is left to "One place to work from".

**Forgetting.** Nothing is forgotten silently. A project whose Discord channel is archived, or that nothing has touched in 90 days, is marked **inactive**: kept, but left out of briefings. Entries are deleted only when the owner says so.

**Notion.** Abogi reads the owner's tasks and may add one, for example a promise from a call, after "Abogi, approve". Something owed to the owner is a task marked as waiting on that person (a "Waiting on" tag if the workspace has no such status). Abogi never edits or closes a task the owner wrote. "Steps that run without approval" decides whether adding a task may later run alone. This needs a Notion connector, which does not exist yet: see "What Notion lets Abogi read and add".

**Storage.** Two documents in the same store as the Profile: one for projects, one for people, each Markdown, as Key Vault secrets with the file fallback the Profile already has. Key Vault keeps every version, so a bad change can be undone. Each secret holds at most 25 KB; about 25 projects at roughly 400 bytes each is about 10 KB. The Notebook is not added to every turn like the Profile: Abogi looks an entry up by any of its names with a tool, and work on the home machine reads entries the same way.

**Changed elsewhere by this answer.** "Where unasked work runs" now watches coding sessions on the home machine only. "After a Zoom call", "One place to work from" and `gaps.md` say "tasks" where they said "open loops".

**Candidate slices this produces** (for "Rank the slices and choose the first"): the Notebook store and its lookup tool; drafting project entries from `~/projects` for the owner to confirm; the Notion connector.

**Not checked**: the shape of the owner's Notion workspace (whether tasks have a status or tag that can mean "waiting on"), and that every project folder has a Discord channel and repository of the same name.
