# What Zoom lets Abogi read

Research for ticket `issues/02-what-zoom-lets-abogi-read.md`. Read on 2026-11-29 from Zoom's own documentation unless a line says otherwise. Facts only, no design.

## Answer

On a paid plan (Pro or higher), an outside program can read, for meetings **the owner hosted**: the AI meeting summary (Markdown, by REST or pushed in a webhook), cloud recording files including a VTT transcript, and the participant list with join and leave times. One unpublished, user-managed "General app" on the owner's own account with a handful of read scopes is enough; no large-org admin is involved.

Nothing exists afterwards unless it was switched on first: Meeting Summary (with auto-start) for summaries, cloud recording plus "Create audio transcript" for transcripts. Only the host or co-host can start either.

For meetings the owner merely attended, Zoom documents no API route. What remains is the summary email if the host shares it, My Notes (owner-side, API not yet published), or a local recording.

Zoom hosts an official MCP server; its transcript tool depends on cloud recording.

## 1. What can exist after a meeting, and what makes it exist

| Artefact | Needs before/during the call | Plan | Recording needed? |
|---|---|---|---|
| AI meeting summary | "Meeting summary with AI" enabled in the host's settings, and started in the meeting (host/co-host) or auto-started | Licensed user on Pro, Pro Plus, Business, Business Plus, Enterprise (and bundles) | No |
| Cloud recording (MP4/M4A, chat) | Cloud recording enabled; host or co-host starts it, or automatic recording | Licensed user on Pro, Business or Enterprise | It is the recording |
| Audio transcript (VTT) | Cloud recording **and** "Create audio transcript" enabled | Pro, Business, Education or Enterprise | Yes, cloud |
| Smart recording (highlights, chapters, next steps) | Cloud recording, audio transcript and "Smart recording with AI" enabled | Pro and up | Yes, cloud |
| In-meeting transcript (no recording) | "Meeting transcript" enabled; host starts it from More > Transcript | Not stated on the page | No |
| Participant list | Nothing to switch on | Pro or higher for the API | No |
| My Notes (owner's private notes and transcript) | My Notes enabled, "Transcribe my meetings with My Notes" on; in someone else's Zoom meeting the host must allow it | Pro, Business, Enterprise, or My Notes standalone | No |
| Computer (local) recording | Host records, or host grants the participant permission | Basic (free) and up | Local file |

Sources and detail:

- **Meeting summary.** Prerequisites: a Licensed user on a Zoom Workplace Pro, Pro Plus, Business, Business Plus, Enterprise, Enterprise Plus or Enterprise Bundle account, with Meeting Summary enabled. "Only the host and co-host can start or stop Meeting Summary" in the meeting; a participant can only ask the host. Not available in breakout rooms. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0058013
- **Summary settings.** An individual user can turn the feature on under Settings > Zoom AI unless an admin has locked it. Sub-settings include "Auto-start when meetings start", "Automatically share summary with" (host only; host, co-hosts and alternative hosts; host and invitees in the organisation; all invitees), "Send an email notification when sharing with participants" (with or without the summary text in the email), and "Auto-delete meeting summaries". https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0057960
- **End-to-end encrypted meetings have no summary.** Stated in the API and webhook prerequisites. https://developers.zoom.us/docs/api/meetings/ and https://developers.zoom.us/docs/api/meetings/events/
- **Cloud recording.** "Automatically enabled for all paid subscribers"; needs a Licensed user on a Pro, Business or Enterprise account. "Only hosts and co-hosts can start a cloud recording." A recording started by a co-host appears only in the host's recording list. Automatic recording exists as a separate setting. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0062627
- **Audio transcript.** Needs a Pro, Business, Education or Enterprise account, cloud recording enabled and audio transcription enabled. "Audio transcripts are saved in VTT format." The transcript arrives after the recording and "may take additional time to process". The article notes transcripts lack capitalisation and punctuation. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0064927
- **Smart recording.** Requires cloud recording, "Create audio transcript" and "Smart recording with AI". https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0061101
- **In-meeting transcript.** Host starts or stops it; participants can request. The documented way to keep it is "Save transcript", which writes a .TXT to `Documents\Zoom` on the device. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0085682
- **Naming.** Zoom's current help pages call the feature "Zoom AI" / "ZoomMate" ("Start Zoom AI" in the meeting); the developer docs and scopes still say "AI Companion". They are the same feature for this ticket.

Unclear or unverified:

- **Free (Basic) plan.** Zoom's marketing page lists summaries for "3 hosted meetings/mo" on Workplace Basic (https://www.zoom.com/en/products/ai-assistant/features/ai-note-taking/features/ai-meeting-summary/), but the help article and the API prerequisites both list Pro and up. Whether a Basic host's summaries are readable by API was not verified; assume not.
- **Transcript retention setting.** The `meeting.aic_transcript_completed` webhook lists a prerequisite setting "Allow meeting hosts to retain and access meeting transcripts". I could not find a help article that describes that setting or its retention period.

## 2. REST API (Meetings API, base `https://api.zoom.us/v2`)

All from https://developers.zoom.us/docs/api/meetings/ (same content as https://developers.zoom.us/docs/api/meetings.md). Scopes are shown as granular scope, then classic scope; the user-level form (no `:admin`) is the one a single user needs.

| Endpoint | Returns | User-level scopes | Stated prerequisites | Rate label |
|---|---|---|---|---|
| `GET /meetings/{meetingId}/meeting_summary` | `summary_content` (full summary in Markdown), `summary_title`, `summary_doc_url`, times. `summary_overview`, `summary_details`, `next_steps`, `edited_summary` are deprecated | `meeting:read:summary` / `meeting_summary:read` | "The host must have a Pro, Business, or higher subscription plan"; host's summary setting enabled; no E2EE | LIGHT |
| `GET /meetings/meeting_summaries` | List of summaries (metadata only, no content) for the **account** | Admin only: `meeting:read:list_summaries:admin` / `meeting_summary:read:admin` | Same | MEDIUM |
| `GET /users/{userId}/recordings` (`me` allowed) | Recordings in a date range, with `recording_files[]` and `download_url` | `cloud_recording:read:list_user_recordings` / `recording:read` | "Must have a Pro or a higher plan"; cloud recording enabled | MEDIUM |
| `GET /meetings/{meetingId}/recordings` | One meeting's recording files | `cloud_recording:read:list_recording_files` / `recording:read` | none listed | LIGHT |
| `GET /meetings/{meetingId}/transcript` | Transcript info with `download_url`, `can_download`, `download_restriction_reason` (`NOT_READY`, `NO_TRANSCRIPT_DATA`, ...) | `cloud_recording:read:meeting_transcript` / `recording:read` | none listed | MEDIUM |
| `GET /past_meetings/{meetingId}` | Topic, start/end, `participants_count`, `has_meeting_summary` | `meeting:read:past_meeting` / `meeting:read` | Meeting ended; under one year old | LIGHT |
| `GET /past_meetings/{meetingId}/instances` | UUIDs of each occurrence | `meeting:read:list_past_instances` / `meeting:read` | Within 15 months | MEDIUM |
| `GET /past_meetings/{meetingId}/participants` | `name`, `user_email`, `join_time`, `leave_time`, `duration` per participant | `meeting:read:list_past_participants` / `meeting:read` | "A paid account with a Pro plan or higher"; within 15 months | MEDIUM |
| `GET /report/meetings/{meetingId}/participants` | Fuller participant report | Admin only: `report:read:list_meeting_participants:admin` | Pro or higher | HEAVY |

Details that matter:

- **Recording file types.** `file_type` includes `MP4`, `M4A`, `CHAT`, `TRANSCRIPT` ("Transcription file of the recording in VTT format"), `CC`, `TIMELINE` and `SUMMARY` ("Summary file of the recording in JSON file format"). `recording_type` includes `audio_transcript`, `summary`, `summary_next_steps`, `summary_smart_chapters`.
- **Downloading.** Send the user's OAuth access token (or the `download_access_token`) as a Bearer token to `download_url`.
- **Date window.** `GET /users/{userId}/recordings` takes `from`/`to` with a maximum range of one month per call.
- **My Notes recordings.** The same list endpoint has `recording_source_type` with `cloud_recording_only` and `my_notes_recording_only`, so My Notes recordings saved to the cloud appear there.
- **Meeting ID versus UUID.** A recurring or reused meeting ID points at the latest instance; use the instance UUID from `/past_meetings/{id}/instances` or from a webhook. UUIDs that begin with `/` or contain `//` must be double URL-encoded.
- **One-participant meetings** are left out of past-participant data unless the account setting "Show one person meetings and webinars on Dashboard and Reports" is on.

Unclear or unverified:

- **Which transcript `/meetings/{id}/transcript` returns.** The reference sits under a "Meeting Transcript" tag, uses cloud-recording scopes, and does not say whether it serves only the cloud-recording transcript or also an AI transcript made without recording. Not verified.
- **Non-hosted meetings.** The docs state only host-side prerequisites and never say an attendee's token can read a summary or transcript. A reply from a Zoom account on the developer forum (December 2023) says of a user-level app "it is expected that you are only getting yours": https://devforum.zoom.us/t/endpoint-to-retrieve-a-meeting-summary-doesnt-work-unless-im-the-host-of-the-meeting-even-if-im-admin/100590. A May 2026 thread asking for attendee-scoped access has no Zoom answer: https://devforum.zoom.us/t/user-level-oauth-api-access-to-ai-companion-summaries-and-transcripts-for-meetings-i-attended-but-did-not-host/143615. Treat API access as hosted-meetings-only.
- **My Notes content.** No public REST endpoint is documented. In a forum thread a Zoom account wrote (April 2026) that API documentation was being prepared, and (July 2026) pointed to the MCP server instead: https://devforum.zoom.us/t/my-notes-transcripts-and-apis/142964. Forum, not reference docs.

## 3. Webhooks

From https://developers.zoom.us/docs/api/meetings/events/ and https://developers.zoom.us/docs/api/webhooks/.

| Event | Fires when | Carries | Stated prerequisites |
|---|---|---|---|
| `meeting.ended` | Host ends the meeting | Meeting id, uuid, topic, start/end | Subscription only |
| `meeting.participant_joined` / `meeting.participant_left` | Each join or leave | Participant name, email, join/leave time | Subscription only |
| `meeting.summary_completed` | Summary becomes available after the meeting | `summary_content` (Markdown), `summary_title`, `summary_doc_url`, meeting uuid/id/topic/times | Host on Pro or higher; Meeting Summary enabled; no E2EE |
| `meeting.aic_transcript_completed` | "The meeting transcript file is completed after a meeting or webinar ends" | `file_id`, `attach_type` (`durable_transcript`), meeting uuid/id/topic | Meeting Summary enabled **and** "Allow meeting hosts to retain and access meeting transcripts"; no E2EE |
| `recording.completed` | Recording is available | `recording_files[]` with `download_url`, top-level `download_token` | "A Pro or higher plan"; cloud recording enabled |
| `recording.transcript_completed` | Recording transcript is available | Same shape, transcript file | "A Business, Education, or Enterprise license"; cloud recording enabled |

- **Scopes** for the summary events are the same `meeting:read:summary` / `meeting_summary:read`; recording events use `cloud_recording:read:recording` / `recording:read`.
- **Download token.** "The download token only lasts for 24 hours after its creation."
- **Endpoint requirements.** A public `https` URL with TLS 1.2+ and a CA-signed certificate. Zoom validates it with a challenge (`endpoint.url_validation`, answered with an HMAC-SHA256 of `plainToken` within 3 seconds) and re-validates every 72 hours. Requests are signed in `x-zm-signature`. Failed deliveries (5xx) are retried three times, at 5, 20 and 60 minutes; then dropped.
- **User-managed apps** can subscribe; the Marketplace option "Only for users who have added this app" limits events to users who installed it.
- **WebSockets.** "Both Server-to-Server OAuth and general apps can use WebSockets." The client opens the connection, sends a heartbeat every 30 seconds, and "any events that occur when the connection is closed will not be delivered." https://developers.zoom.us/docs/api/websockets/ The page does not say in so many words that this replaces a public endpoint, but the connection is outbound from the client.

Unclear or unverified:

- **Plan mismatch for transcripts.** The `recording.transcript_completed` webhook says Business/Education/Enterprise, while the help article for audio transcripts includes Pro. Not resolved.
- **Fetching the `aic_transcript_completed` file.** The event gives a `file_id`; I did not find the documented call that turns that id into content.
- **Reliability.** Forum threads report missing `recording.transcript_completed` and `meeting.summary_completed` deliveries (for example https://devforum.zoom.us/t/ai-companion-meeting-summary-webhook-event-missing/144225). Anecdotal.

## 4. App type and OAuth for one user

- **App types.** A "General app" is either user-managed ("has access to only the user's authorized data") or admin-managed ("Account admins add and manage the app"). Server-to-Server OAuth is for "server-to-server interaction with Zoom APIs to manage your account". https://developers.zoom.us/docs/integrations/create/
- **Who can create one.** "You are either the Zoom account owner, account admin, or have been assigned the Zoom for developers role." The sole user of a personal paid account is its owner.
- **No Marketplace review for own use.** On the app's Local Test page, "To add the app for your own account, select Add App Now and then Allow." Unpublished apps are limited to members of the developer's own account. Same page.
- **Tokens.** "Access tokens expire after one hour." "Refresh tokens expire after 90 days." Each refresh returns a new refresh token: "always use the latest refresh token for the next refresh request." Changing scopes or webhook settings forces re-authorisation. https://developers.zoom.us/docs/integrations/oauth/
- **Server-to-Server alternative.** On a one-person account the owner can also create a Server-to-Server OAuth app: no user consent step and no refresh token (request a new token each hour), but it holds account-wide `:admin` scopes. It is the only way to call the admin-only endpoints above (`/meetings/meeting_summaries`, `/report/...`).
- **Minimum user-level scopes** for everything in section 2: `meeting:read:summary`, `meeting:read:past_meeting`, `meeting:read:list_past_instances`, `meeting:read:list_past_participants`, `cloud_recording:read:list_user_recordings`, `cloud_recording:read:list_recording_files`, `cloud_recording:read:meeting_transcript` (classic equivalents: `meeting_summary:read`, `meeting:read`, `recording:read`).

Not verified: the scope overview page (https://developers.zoom.us/docs/integrations/oauth-scopes-overview/) rendered empty when fetched, so the statements about `:admin` scopes rest on the per-endpoint scope lists.

## 5. Official MCP server

- **It exists and is hosted by Zoom.** Example endpoint `https://mcp.zoom.us/mcp/zoom/streamable`, with regional gateways (`mcp-us`, `mcp-eu`, `mcp-au`, `mcp-ca`, `mcp-in`, `mcp-sa`, `mcp-sg`). "Zoom's MCP servers cover meetings, recordings, transcripts, notes, chat, and docs." https://developers.zoom.us/docs/mcp/
- **Auth.** "Use OAuth 2.1 with the authorization code grant and PKCE." Only manual client registration is supported: create a General app in the Marketplace and add the scopes for the tools used. Prerequisites listed: "A Zoom account with admin or developer authorizations" and "Licenses for respective Zoom products". https://developers.zoom.us/docs/mcp/servers/connect-to-zoom-mcp-servers/
- **Rate limits** are shared with the REST API at account level. https://developers.zoom.us/docs/mcp/servers/
- **Tools.** Zoom's developer pages that I could fetch do not list tool names. Zoom's own skills repository (https://github.com/zoom/skills, `skills/zoom-mcp/SKILL.md`) lists for the default server: `search_meetings` (`meeting:read:search`, with an `include_zoom_my_notes` flag), `search` (`agentic_search:read:search`), `get_meeting_assets` (`meeting:read:assets`), `get_recording_resource` (`cloud_recording:read:content`), `recordings_list` (`cloud_recording:read:list_user_recordings`), and `get_file_content` (`docs:read:export`, exports a Canvas or My Notes file as Markdown). It recommends a user-managed General app and says Smart Recording and Meeting Summary must be on for the search and asset tools to return anything useful. It also says to confirm with a live `tools/list`.
- **Announcement.** Zoom's 18 May 2026 news post says the MCP server lets users pull "meeting summaries, transcripts, recordings, notes, action items" and My Notes into third-party AI tools. https://news.zoom.com/zoom-mcp-expanded-capabilities/

Unclear or unverified:

- **Transcripts still need cloud recording.** In the forum thread above, a Zoom account recommended `get_recording_resource` for transcripts and, when a user got "This recording does not exist" for a meeting with AI on but no cloud recording, replied "this is dependent on cloud recording". Forum only.
- **Docs are inconsistent.** Another Zoom page gives a different Meetings endpoint (`https://zoom.us/mcp/meeting/streamable`), the page `https://developers.zoom.us/docs/mcp/zoom/` linked from the overview returned 404, and no page states GA/beta status, plan requirements or a stability promise. I did not connect to the server, so the tool list is unconfirmed against the live service.

## 6. Fallbacks without the API

- **Summary email.** If the host's sharing setting includes the owner, Zoom emails the summary with the meeting topic as the subject. The email holds the summary text or, depending on the host's setting, only a link that needs sign-in. Recipients must have been signed in to Zoom during the meeting; ad hoc joiners (shared link, in-meeting invite) and unauthenticated users get nothing. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0058013 and https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0057960
- **Recording emails.** After a cloud recording the host gets one email when the recording is ready and a second when the transcript is ready. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0064927
- **Computer (local) recording.** Works on a Basic (free) account, desktop app only. "The host must record the meeting or grant the ability to record to a participant." Files are `video[number].mp4` and `audio[number].m4a` in the default Zoom recording folder; an option saves one audio file per participant. No transcription is included. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0076922
- **Saved in-meeting transcript.** "Save transcript" in the Transcript panel writes a .TXT under `Documents\Zoom`. Needs the host to have started the transcript and a manual click. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0085682
- **My Notes.** Runs on the owner's device using microphone and system audio, including for third-party meeting apps. Notes "aren't automatically shared with meeting or webinar hosts or participants" and live at mynotes.zoom.us. In a Zoom meeting hosted by someone else the host must allow participants to transcribe with My Notes, and can stop it. https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0083849

## 7. What was not checked

- Nothing was tested against a live account; every claim is from documentation or, where marked, the developer forum.
- Which plan and settings the owner's own account has.
- Realtime media streams and meeting bots (in-call capture) were out of scope; this ticket is about reading after the meeting.
- Current API rate-limit numbers per plan.
