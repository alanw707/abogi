# One place to work from

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 08

## Question

The owner wants everything in one interface. Is that place the Discord hub they already use, voice, a new page that gathers projects, sessions and tasks, or Discord for talking plus a page for seeing? What must be visible there at a glance?

## Answer

Resolved 2026-12-02 with the owner.

**The decision.** The one place is Discord: Abogi's own channel in the hub, for talking and for seeing. Voice from the tray is the same conversation by speech when the owner is at the PC. There is no page for now.

**Seeing.**

- **The board.** One pinned message at the top of Abogi's channel, edited in place (see [GLOSSARY.md](../../../GLOSSARY.md)). In this order: what waits on the owner (approvals and errand questions, each with a link to where it waits); errands and their state; sites or posts that raised an alert today; Notion tasks due today. Calendar, mail and markets stay in the briefing. Editing the board pings no one, so it also updates during quiet hours.
- **The Notebook.** Read by asking: "show me the entry for" a project prints it in Abogi's channel, and "list my projects" prints the names with active or inactive. The `edit` command stays for clean-ups. This settles what "What the notebook holds" left open.
- **When a page comes back.** On one of two signs: the board no longer fits in one Discord message (2,000 characters), or the owner keeps asking for a view Discord cannot show, such as a week of errands or a table of sites.

**Talking.**

- **A thread per errand.** Each errand gets its own thread under Abogi's channel; its questions, answers and reports stay there. The thread is archived, not deleted, when the errand is done. The channel itself keeps briefings, alerts and ordinary conversation.
- **Tagged in a project channel.** Abogi reads that channel's last 20 messages and takes the project from the channel's Notebook entry, so "carry on with this" works there. It still posts nothing in a project channel unasked.
- **Approval with several conversations.** Each thread, and the main channel, is its own conversation. "Abogi, approve" covers only the step read back in the place where it is typed; it never reaches another thread. This keeps the rule of [ADR 0004](../../../docs/adr/0004-approvals-enforced-in-code.md) (the turn right after the read-back) and says which conversation that turn belongs to.
- **By voice.** The tray has no threads, so Abogi names the project when it speaks a question or a read-back. With one thing waiting, the owner just answers. With two or more, the owner names the project; otherwise Abogi asks which and approves nothing.

**Smaller parts.**

- **The tray.** It starts at sign-in and is restarted when it stops, like the Discord bot.
- **Voice away from the PC.** A Discord voice message counts as a spoken turn and is answered in text. An approval is not accepted from a voice message at first: the owner types the phrase. Abogi does not speak back on the phone.
- **Files.** Outward only: Abogi may attach a file an errand produced, or a long report in place of a wall of text. It does not yet read pictures or files the owner sends.

**Changed elsewhere by this answer.** The map's fog loses "The tray" and gains "A page for seeing".

**Candidate slices this produces** (for "Rank the slices and choose the first"): the board; a thread per errand, with approvals kept to their own conversation; reading around a tag in a project channel; showing and listing Notebook entries on request; the tray's restart task; Discord voice messages as a spoken turn; attaching files.

**Not checked**: that the board's four parts fit in 2,000 characters on a busy day; that the approval code can keep one pending step per thread (today it knows one conversation per channel); whether the hosted agent can take the audio of a Discord voice message, or the bot must transcribe it first; Discord's limits on how often a message may be edited.
