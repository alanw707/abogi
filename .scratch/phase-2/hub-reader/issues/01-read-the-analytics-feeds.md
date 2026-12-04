# 01: Read the analytics feeds

**What to build:** The bot reads the hub's briefings group: each `ga4-` channel's last 10 posts, parsed by code into site, day, sessions, users and new users, and the times of the posts in the brief channel. See [the spec](../../issues/19-spec-hub-reader.md).

**Blocked by:** None (can start immediately).

**Status:** done

- [x] A pure parser for an analytics post; a post that does not match gives nothing.
- [x] `HubReader` finds the server from Abogi's channel, the group by `ABOGI_HUB_GROUP` (default "Briefings"), its `ga4-` channels and the brief channel (`ABOGI_HUB_BRIEF`, default `morning-briefs`).
- [x] Tests over Discord-shaped messages with made-up sites.
