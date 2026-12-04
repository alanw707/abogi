# 01: The tray restarts itself

**What to build:** `scripts/abogi-tray.ps1 -Install` adds a scheduled task, "Abogi Tray", that starts the voice tray at every sign-in, hidden, and restarts it 30 seconds after a crash. Choosing Quit in the tray ends it until the next sign-in. `-Remove` undoes it. See [the spec](../../issues/18-spec-heartbeat.md).

**Blocked by:** None (can start immediately).

**Status:** done

- [x] `-Install` registers and starts "Abogi Tray" (at sign-in, interactive, one copy at a time); `-Remove` stops and removes it.
- [x] The script restarts the tray after a non-zero exit, 30 seconds later, and stops after exit code 0 (Quit).
- [x] Each start and stop is written to `%LOCALAPPDATA%\abogi\tray.log`.
- [x] The README says how to install it, and that the first Azure sign-in is done by running the script by hand once.
