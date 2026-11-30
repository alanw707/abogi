# What Notion lets Abogi read and add

Type: research
Status: resolved

## Question

The owner keeps tasks in Notion, and "What the notebook holds" made Notion the home of everything owed. What does Notion's public API let an outside program do with one person's workspace: sign in (an internal integration token or OAuth, and what the owner must share with it), list and search tasks in a database, read a task's status and tags, and add a task? Is there an official Notion MCP server that would serve instead, as calendar weighed in ADR 0003? What are the rate limits, and does any of it cost money on the owner's plan?

## Answer

Notion's REST API covers all of it. A program finds the task database with search, queries its data source with filters on status, select and multi-select, reads each task's properties, and adds a task with `POST /v1/pages`. It signs in as one person in one of three ways. An internal connection token (made by a workspace owner) reaches only the pages and databases the owner adds it to through `•••` > Connections, with Read and Insert content switched on. A personal access token acts as the owner across everything the owner can see and expires after at most a year. OAuth is the third. Limits are 180 requests a minute per connection (600 on Business and Enterprise) and about 3 data-source queries a second. No API fee is documented, and a single-member Free workspace has no block cap. Notion hosts an official MCP server at `mcp.notion.com/mcp`. It needs interactive OAuth with PKCE (refresh tokens last at most 180 days); a bearer MCP token that skips the browser exists only on Business and Enterprise. Its open-source local server is no longer maintained. Not confirmed: the inheritance rule for database rows and the exact Free/Plus MCP query allowance.

Detail and sources: [research/16-what-notion-lets-abogi-read-and-add.md](../research/16-what-notion-lets-abogi-read-and-add.md)
