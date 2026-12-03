# Steps only the owner can see run without approval

[ADR 0004](0004-approvals-enforced-in-code.md) holds every call to an outward tool for "Abogi, approve", and each tool says once whether it is outward. That made a post in Abogi's own private Discord channel need approval just like a post in a channel others read, although only the owner sees it. With errands reporting in threads and a board kept current in that channel, holding each of those posts would make the owner approve messages to themself.

A step is outward when someone other than the owner can see it. So a tool may give the core a check on its arguments in place of a fixed yes or no: `post_to_discord` is outward unless its channel is Abogi's own channel or one of its threads. Those are named in configuration, never by the model or by anything Abogi has learned, so text Abogi reads still cannot make a step run. A tool with no check is outward.

Privacy is checked, not assumed. The bot reads the channel's permissions when it starts and before each step that runs alone; if anyone besides the owner and the bot can read it, posts there are held again and the owner is told once. Steps that run alone are recorded in the History, marked as such.

Nothing that others can see runs alone. A step that does later must first pass evaluations that include attempts to trigger it from text Abogi reads, then a period in which Abogi only records what it would have run.

Two smaller changes to ADR 0004: a fixed bundle, such as pushing a branch and opening its pull request, is one tool with one read-back, and the model never combines steps itself; and a step held in an errand's thread waits 24 hours instead of 10 minutes. Losing a held step stays safe.
