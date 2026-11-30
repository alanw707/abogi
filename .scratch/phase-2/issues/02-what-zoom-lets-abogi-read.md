# What Zoom lets Abogi read

Type: research
Status: resolved

## Question

With one owner's Zoom account, what can an outside agent read after a meeting: cloud recordings, transcripts, AI Companion summaries, the participant list? Which plan and which settings does each need, what does the API or an MCP server offer, and what must be switched on before a call for anything to exist afterwards?

## Answer

On a paid plan (Pro or higher), an outside program can read, for meetings the owner hosted: the AI meeting summary (Markdown, by REST or pushed in a webhook), cloud recording files including a transcript, and the participant list. One unpublished app on the owner's own account with a few read scopes is enough. Nothing exists afterwards unless it was switched on before the call: Meeting Summary with auto-start for summaries, cloud recording with audio transcript for transcripts. The summary is the cheap route and needs no recording. For meetings the owner only attended, Zoom documents no API route; what remains is the summary email if the host shares it, or a local recording. Zoom hosts an official MCP server whose transcript tool depends on cloud recording. All of this comes from documentation; nothing was tested against a live account.

Detail and sources: [research/02-what-zoom-lets-abogi-read.md](../research/02-what-zoom-lets-abogi-read.md)
