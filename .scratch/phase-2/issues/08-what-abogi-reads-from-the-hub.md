# What Abogi reads from the hub

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 01

## Question

Hermes stays and Abogi reads its output. Which hub channels does Abogi read unasked, and what does it do with them: one briefing that covers Hermes's posts, analytics and health checks; alerts when a site's numbers or health change; nothing until asked? This also settles the open choice from gaps.md on how the tray and Discord share alerts, and quiet hours.

## Answer

Resolved 2026-11-30 with the owner.

**What Abogi reads unasked.** The hub's briefings group: Hermes's morning brief, the analytics channel for each site, and Hermes's health checks. Project channels are read only when the owner works on that project ("Starting work on a project by name"). The loose channels (inbox alerts, leads, drafts) were never sampled and stay in the fog.

**The morning briefing.** At 07:00, the first moment every input is in (the last analytics feed posts the evening before, Hermes's brief at 05:00) and quiet hours have ended. It opens with one line saying Hermes's brief is in and anything unusual in it, then covers only what Hermes lacks: mail, coding sessions, one line per site's analytics, and Notion tasks (once the Notion connector exists). It does not repeat weather or markets, and there is no emailed copy.

**Alerts from the hub**, alongside the existing meeting-soon and listed-sender alerts:

- a site's traffic below half its 7-day average;
- a store day with no paid orders, or refunds above orders;
- an expected post that has not arrived: Hermes's morning brief by 06:00, or an analytics feed by its usual time plus an hour. This also catches Hermes being down, which its own watchdog cannot report.

Restarts and recoveries that Hermes posts about itself are read but not alerted on. The thresholds start as guesses; the owner corrects them as they prove noisy.

**Delivery.** Every briefing, alert and research report posts in Abogi's own private channel in the hub's briefings group, readable only by the owner and the bot. The voice tray also speaks a briefing or alert when it is running and the PC was used in the last 10 minutes. One process raises each alert once ("Where unasked work runs"), so the two channels saying it is not a duplicate. This settles the open choice in `gaps.md`. Research reports no longer go to Gmail drafts; Abogi drafts an email only when asked.

**Quiet hours.** 22:00 to 07:00. Alerts raised in those hours are held and given in the next briefing. Nothing breaks through.

**Not decided here.** Reports sent to clients about their sites. That is an outward step with its own shape, and it stays in the map's fog for the ranking.

**Candidate slices this produces** (for "Rank the slices and choose the first"): Abogi's channel with briefings, alerts and research reports posted there, plus quiet hours (the "Discord bundle" in `gaps.md`); the hub reader that joins the analytics feeds into briefing lines; the hub alerts, including late feeds.

**Not checked**: what an analytics post actually contains, field by field, so the thresholds can be computed from it; whether the bot can create a private channel in the hub with its current permissions.
