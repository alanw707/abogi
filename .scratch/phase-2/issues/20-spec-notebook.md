# Spec: Notebook

Type: spec
Status: done
Label: done
Slice: 4 of [Rank the slices](15-rank-the-slices.md)
From: [07](07-what-the-notebook-holds.md), [12](12-one-place-to-work-from.md)

## Problem Statement

The owner has to tell Abogi where a project is every time: its folder, its Discord channel, its repository, its site. Nothing Abogi keeps knows the owner's projects or the people they work with, so later slices (a project report by name, errands) have nothing to start from.

## Solution

A Notebook of project and person entries, kept next to the Profile. Abogi drafts one project entry per folder in `~/projects` on the home machine; the owner corrects the draft once and confirms it. After that, Abogi looks entries up by any of their names, shows one or lists them on request, and changes a field when the owner tells it, saying what it changed.

## Facts checked (2026-12-04, read-only)

- `~/projects` on the home machine has 28 folders, 23 of them git repositories.
- The hosted agent cannot reach the home machine, so drafting runs there.
- The Profile's store (Key Vault secret or file) holds at most 25 KB a secret.

## Decisions (grilled with the owner, 2026-12-04, recommended answers taken)

1. **Where the draft is made**: a command on the home machine, `uv run --env-file .env python -m abogi.notebook draft`.
2. **How fields are filled**: the repository from `git remote get-url origin`; the Discord channel by matching the folder name against the channels of the hub's server (the bot's token); the site from the GitHub repository's website field (through `gh`, when it is installed and signed in); the name from the folder. Client and Notion page are left for the owner. A field with no match is left out, never guessed.
3. **Confirming**: `draft` writes `history/notebook-draft.md` (git-ignored); the owner edits it and runs `python -m abogi.notebook confirm`, which saves it.
4. **Format**: two Markdown documents, `abogi-notebook-projects` and `abogi-notebook-people`. Each entry is a `## Name` heading and `- Field: value` lines (Also called, Folder, Machine, Discord, Analytics, Repository, Site, Client, Notion, Handoff, Status). Empty fields are left out.
5. **Finding by a misheard name**: exact name or "Also called" name, ignoring case, spaces and punctuation; then close spellings (similarity 0.8 or more). Several matches: "which one?"; none: "no entry", with the closest names.
6. **Changing from conversation**: runs alone (only the owner sees the Notebook, [ADR 0005](../../../docs/adr/0005-private-steps-run-alone.md)), says the old and new value, and is recorded in the History as "ran alone". Deleting an entry needs "Abogi, approve".
7. **People and inactive projects**: people entries have the store and tools but no drafting. A drafted project is inactive when its last commit and its folder are both older than 90 days, or its Discord channel is in a category whose name contains "archive". Rerunning `draft` keeps the saved entries, fills only fields they lack, and lists proposed status changes at the top of the draft; nothing changes until `confirm`. Projects on the laptop ("laptop, through Hermes") are added by telling Abogi.

## Implementation Decisions

- `abogi.notebook` holds the format (parse and render), the matching, `Notebook` over the Profile's `Store`, its tools and the owner command (`draft`, `confirm`, `show`, `edit`).
- `abogi.notebook_draft` gathers a folder's facts and turns facts into entries; the gathering is the only part that touches the machine, Discord or GitHub.
- Tools: `look_up_notebook` (show one entry), `list_projects`, `note_in_notebook` (set a field, creating the entry; runs alone through the loop's per-call check), `forget_notebook_entry` (outward, read back first). They join the Profile's tools.
- A change that would make a document larger than 25,000 characters is refused, and says why.

## Testing Decisions

Pure tests: parse and render round-trip; matching (exact, alias, close spelling, several, none); setting a field and its reply; the size limit; drafting from made-up folder facts (matches, empty fields, the inactive rule, a rerun that keeps owner edits and lists status changes); `confirm` saving the file. Through the loop: `note_in_notebook` runs without approval and is reported as ran alone; `forget_notebook_entry` is held. Reading folders, Discord and GitHub for real is not tested.

## Out of Scope

A page for the Notebook; adding Notion pages (slice 5); coding sessions per project (found by folder later); marking projects inactive by itself over time.
