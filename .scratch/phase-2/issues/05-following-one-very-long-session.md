# Following one very long session

Type: research
Status: resolved

## Question

The owner's video production runs in a single Codex session that has been open for months; its transcript file is about 3.5 GB and still growing. How does src/abogi/sessions.py read session files today, what does it do with a file that size, and what is the cheapest way to report the last request, the last reply and whether the session is waiting, by reading only the end of the file? Read the code and measure; do not load the whole file.

## Answer

Size is not the problem: `sessions.py` already reads only the first line and the last 400 KB of each file and picks sessions by modified time, so the 3.5 GB session is included and costs about 0.02 seconds. Coverage is the problem. The session is driven by a goal and by automation, so the owner's last typed request usually sits far before the end (a median of 21 MB back), and the 400 KB tail misses it about 93% of the time; mid-turn, about one time in six the session drops out of the digest entirely. The last reply and idle-or-working can be read cheaply from lifecycle records the code skips today. The request needs a one-time backward walk reading only the start of each line, then a remembered offset. The file has no record for a pending question, so "it asked the owner something" cannot be told apart from "it finished".

Detail and measurements: [research/05-following-one-very-long-session.md](../research/05-following-one-very-long-session.md)
