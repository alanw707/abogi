# Spec: Hub reader

Type: spec
Status: done
Label: done
Slice: 3 of [Rank the slices](15-rank-the-slices.md)
From: [01](01-what-hermes-posts-in-the-hub.md), [08](08-what-abogi-reads-from-the-hub.md); [slice 1](17-spec-abogis-channel.md)

## Problem Statement

Hermes posts a nightly analytics summary for each client site in the hub's briefings group, and a morning brief at about 05:00. The owner has to open every analytics channel to see how the sites did, nothing joins them or says which needs attention, and nothing notices when a post does not come, so Hermes being down goes unseen.

## Solution

The bot reads the briefings group itself. The morning briefing opens with whether Hermes's brief came in, and ends with one line per site for yesterday, written by code. Two kinds of alert join the existing ones: a site's traffic falling below half its 7-day average, and an expected post that has not arrived.

## Facts checked (2026-12-04, read-only)

- Each analytics post's title says the site and the day, such as `GA4 Daily — <site>** (Dec 3, 2026 PT)`, and every post has one line `Sessions: N | Users: N | New: N`, even on a day with no traffic.
- Each feed posts at its own time: some just after midnight, the store's at about 20:15. Hermes's morning brief comes at about 05:00, in several parts.
- The store's posts carry no orders or refunds.
- The health checks are restart and recovery notices, which "What Abogi reads from the hub" already said are read but not alerted on.

## Decisions (grilled with the owner, 2026-12-04, recommended answers taken)

1. **Reading**: by code, with patterns for the title and the `Sessions` line. A post that does not match counts as not arrived.
2. **The store-orders alert**: dropped for this slice. The posts hold no orders; reading the store's own API is left in the map's fog.
3. **Traffic drop**: alert when yesterday's sessions are below half the site's 7-day average, and only when that average is at least 20 sessions a day.
4. **Late posts**: each feed's usual time is the middle of its last 7 posting times; it is late one hour after that. Hermes's brief is late at 06:00 with nothing posted since midnight.
5. **Site lines**: written by code under "Sites yesterday", one line per site, such as "example.com: 68 sessions, 66 users (up 15% on the 7-day average)", after the model's part and before held alerts.
6. **Hermes's brief**: code opens the briefing with "Hermes's brief came in at 5:01 AM." or "Hermes's brief has not come in." Noticing anything unusual in it waits for a later slice.
7. **Which channels**: every channel in the group named by `ABOGI_HUB_GROUP` (default "Briefings"), in the server of Abogi's channel, whose name starts with `ga4-`; the brief is the channel `morning-briefs` (`ABOGI_HUB_BRIEF`). The site's name comes from the post's title.

## Implementation Decisions

- `abogi.skills.hub` holds the pure parts (parse a post, the usual time, the site lines, the alerts) over a `Hub` snapshot, and `HubReader`, which fetches the snapshot through the bot's Discord token: the server from Abogi's channel, the group's channels, and the last 10 messages of each feed and of the brief channel.
- `Unasked` takes an optional hub. Its alerts join the alert check's, through the same `AlertQueue`, so each is said once and held in quiet hours. Its briefing parts wrap the model's briefing. A hub that fails to read is logged and skipped; the briefing still goes out.
- Alert ids carry the site and the day, so a drop or a late post is said once per day.

## Testing Decisions

Pure tests over Discord-shaped messages with made-up sites: parsing (with and without traffic, a post that does not match); the usual time; site lines with and without 7 days of history; a drop alert only above 20 a day; a late feed and a late brief, said once; and through `Unasked.step` with a fake hub: the opening line and site lines in the briefing, hub alerts posted and held like the others. The live Discord reads are not tested.

## Out of Scope

Orders and refunds; anything unusual inside Hermes's brief; the loose channels (inbox alerts, leads, drafts); reports to clients.
