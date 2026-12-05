# Spec: errands through Hermes (slice 11)

From ["Starting work on a project by name"](10-starting-work-on-a-project-by-name.md) ("A project on the laptop"), built on [Errands](25-spec-errands.md). Decided with the owner on 2026-12-04 (all recommended answers).

## Decisions

1. **Which projects.** A notebook entry with `Machine: laptop` and a `Discord` channel. A laptop project without a channel gets no errand, and Abogi says it can't reach Hermes for it.
2. **The message is held.** `start_errand` on a laptop project is an outward step, read back as "Post to Hermes in #channel: <job>", and waits for "Abogi, approve" (ADR 0004). The message is the job in the owner's words, and it tags no one.
3. **Hermes's reply.** The bot posts after approval and reads the channel every 30 seconds. Only messages from Hermes's own Discord user id (`ABOGI_HERMES_ID`) count. A reply that ends in a question leaves the errand waiting on the owner; any other reply marks it done, with the reply as its note. No reply in two hours: stopped, "No reply from Hermes". Without `ABOGI_HERMES_ID` nothing is posted, and the errand says why.
4. **Carry on and stop.** "Carry on" posts the owner's answer, held the same way. "Stop" only marks the errand stopped, because Abogi can't stop Hermes. Such an errand has no thread, copy or branch; its notes go to Abogi's channel. It doesn't count toward the two sessions at a time, but a project still has one errand at a time, so "carry on" knows which errand is meant. `open_pull_request` refuses: there is no branch here. A bot restart leaves it waiting for the reply.
5. **Where it runs.** The approval happens in the hosted agent, and the posting and watching in the bot's errand runner, like home errands.

## Not checked

That Hermes answers a message in a project channel; that its replies carry its user id rather than a webhook's.
