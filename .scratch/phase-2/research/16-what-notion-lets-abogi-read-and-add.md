# What Notion lets Abogi read and add

Research for ticket `issues/16-what-notion-lets-abogi-read-and-add.md`. Read on 2026-11-29 from Notion's own developer docs (developers.notion.com), help centre (notion.com/help) and GitHub organisation (github.com/makenotion). Facts only, no design. Nothing was tested against a live workspace.

## Answer

The public REST API (`https://api.notion.com/v1`, current `Notion-Version` `2026-03-11`) can do everything the ticket asks: find the task database, query it with filters on status, select and multi-select properties, read each task's properties, and create a task as a new row. There are three ways to sign in as one person: an internal connection token (sees only the pages and databases the owner adds it to), a personal access token (acts as the owner and sees everything the owner sees, expires after at most a year), or OAuth. A connection is limited to 180 requests a minute (600 on Business and Enterprise), with about 3 data-source queries a second. No API fee is documented; the limits differ by plan.

Notion hosts an official MCP server at `https://mcp.notion.com/mcp`. It signs in by interactive OAuth with PKCE (access tokens about 8 hours, refresh tokens at most 180 days). A bearer "MCP token" that needs no browser sign-in exists only on Business and Enterprise. Notion's open-source local MCP server is no longer maintained.

## 1. Signing in

| Way in | Who can create it | What it can reach | Lifetime | Source |
|---|---|---|---|---|
| Internal connection token | Workspace owner (on Free and Plus only owners; on Business and Enterprise owners can let members) | Only pages and databases someone has added the connection to | Static; the docs give no expiry | developers.notion.com/docs/authorization; notion.com/help/create-integrations-with-the-notion-api |
| Personal access token (PAT) | Full workspace members, by the workspace's PAT policy (Free: owners only; Plus: all members; Business: owners by default; Enterprise: owners and selected groups by default) | Whatever its creator can reach; no "Add connections" step | 7, 30, 90, 180 days or 1 year; 1 year if none chosen | developers.notion.com/guides/connections-and-tokens/personal-access-tokens.md |
| OAuth (public or scoped connection) | Developer registers it in the Developer portal | Pages the user picks in Notion's page picker during consent | Access token lifetime not stated; refresh returns a new access token and a new refresh token | developers.notion.com/docs/authorization |

- **Internal token.** "Internal connections use a static credential called an internal connection API token." It is created in the Developer portal by a workspace owner and found on the Configuration tab; it is sent as `Authorization: Bearer ...` on every request. The docs say never to store it in source code. https://developers.notion.com/docs/authorization
- **What the owner must share.** A connection "can't access a page until someone shares it"; otherwise requests fail. To share: open the page or database, `•••` > `More` > `Connections` > `Add connections`, pick the connection. Remove it with `Disconnect`. https://developers.notion.com/docs/authorization and https://www.notion.com/help/add-and-manage-connections-with-the-api. Querying a database that is not shared returns 404. https://developers.notion.com/reference/query-a-data-source
- **Capabilities** are chosen per connection, in any combination: Read content, Update content, Insert content; Read comments, Insert comments; and a user-information level (none, without email, with email). Insert content allows creating pages but "does not grant reading full objects"; Read content alone does not allow updates. https://developers.notion.com/reference/capabilities. Reading and adding tasks needs Read content and Insert content; changing a task's status later would also need Update content.
- **PAT.** "Personal access tokens (PATs) let one Notion user call the Notion API or work with Notion Workers." Each belongs to one workspace. "If the creator loses access to a page or leaves the workspace, the PAT loses that access too." Notion describes PATs as suited to work owned by one user. The creator or a workspace admin can revoke it, and it stops working at once. https://developers.notion.com/guides/connections-and-tokens/personal-access-tokens.md
- **OAuth.** The authorization URL carries `client_id`, `redirect_uri`, `response_type=code`, `owner=user`; the user picks pages; the code is exchanged at the token endpoint with HTTP Basic auth (client ID and secret); the response holds an access token, refresh token, bot ID and workspace details. Refresh uses `grant_type=refresh_token`. https://developers.notion.com/docs/authorization

Not confirmed:

- **Child pages and rows.** Neither the developer docs nor the help pages I read say in so many words that adding a connection to a database also covers every row in it. The query endpoint returns rows of a shared database, which implies it, but I found no sentence stating the inheritance rule.
- **Internal token expiry.** The docs call it static and give no expiry or rotation rule.
- **OAuth access-token lifetime for the REST API** is not stated on the authorization page.
- Whether a PAT works with the hosted MCP server: the PAT page mentions only the REST API.

## 2. Finding, reading and adding tasks

Since API version `2025-09-03` a database holds one or more **data sources**; the schema lives on the data source and most row operations take a `data_source_id`. Get it from `GET /v1/databases/{database_id}`, in the `data_sources` array. Older versions still work for single-source databases, but the change "is not backwards-compatible": once a second data source is added, older connections can fail. https://developers.notion.com/guides/get-started/upgrade-guide-2025-09-03.md

| Job | Call | Capability | Notes | Source |
|---|---|---|---|---|
| Find the task database | `POST /v1/search` with `filter: {property: "object", value: "data_source"}` | Access to the item | Matches titles only; sort by `last_edited_time` or relevance; cursor pagination; "Search excludes duplicate linked databases"; Notion warns against treating results as a complete inventory | https://developers.notion.com/reference/post-search |
| List and filter tasks | `POST /v1/data_sources/{data_source_id}/query` | Read content (403 without) | Filters on `status` (`equals`, `does_not_equal`, plus `group_equals` behind a beta header), `select` and `multi_select` (`equals`, `contains`, `does_not_contain`), `date`, `checkbox`, `people` and more, nested with `and`/`or`; sorts by property or created/edited time; cursor pagination; at most 10,000 results per query; `filter_properties` trims the returned properties; `archive_status` defaults to active | https://developers.notion.com/reference/query-a-data-source |
| Read a task's status and tags | Same query (rows are page objects with `properties`), or retrieve the page | Read content | Status, select and multi-select values come back as objects with `id` and `name` | https://developers.notion.com/reference/query-a-data-source and https://developers.notion.com/reference/post-page |
| Add a task | `POST /v1/pages` with `parent: {data_source_id: ...}` | Insert content (403 without) | Property names or IDs "must match the parent data source's schema"; `status`, `select`, `multi_select` take an `id` or a `name`; `date` takes `start` (optional `end`, `time_zone`); formula, rollup, ID and timestamp properties are read-only; body can be given as `markdown` (version `v2`); `template` can apply the data source's default template, applied asynchronously | https://developers.notion.com/reference/post-page |

- With no `sorts`, "Notion doesn't guarantee any particular sort order." https://developers.notion.com/reference/query-a-data-source
- An internal connection must give a parent when creating a page; only public connections and PATs can create a private workspace-level page. https://developers.notion.com/reference/post-page

Not confirmed: the maximum `page_size` for search and query is not stated in the parts of the reference I read (the long pages were only partly fetched); the older-API default was 100, but I did not see that number on the current pages.

## 3. Rate and size limits

From https://developers.notion.com/reference/request-limits unless stated.

- **Per connection:** Business and Enterprise "600 requests per minute (an average of 10 per second)"; all other plans "180 requests per minute (an average of 3 per second)".
- **Data source queries:** a separate limit of about 3 requests per second per connection.
- **Per workspace:** a shared budget across all connections, scaled to plan; its `Retry-After` can exceed a minute. No number is given.
- **On a limit:** HTTP 429, code `rate_limited`, a `Retry-After` header in seconds (at most 60 for the per-connection limit), and `additional_data.rate_limit_reason`. Retry 429 and 529; retry 5xx only for GET or DELETE; a 503 on a write may have saved, so read before retrying.
- **Sizes:** rich text 2,000 characters per text object; arrays (blocks, multi-select options, relations, people) 100 elements per request; whole payload 1,000 blocks and 500 KB.
- "In the future, Notion plans to adjust rate limits to balance for demand and reliability."
- **MCP** "uses the standard API request limits" and "Every tool call counts toward them"; it retries once if the wait is 2 seconds or less, otherwise returns a `rate_limited` tool error. https://developers.notion.com/guides/mcp/rate-limits.md. The page does not say whether MCP and REST calls draw on one shared pool.

## 4. Official MCP server

- **Hosted server:** "The remote server URL is `https://mcp.notion.com/mcp`" (Streamable HTTP). The legacy SSE endpoint `https://mcp.notion.com/sse` retires on 23 February 2027. Clients without remote support can bridge with `mcp-remote`. https://developers.notion.com/guides/mcp/get-started-with-mcp
- **Sign-in:** interactive OAuth in the browser for most clients. For a custom client: PKCE is mandatory (S256); client registration by existing client ID, a Client ID Metadata Document, or dynamic registration; "Access tokens currently last about eight hours"; "Refresh tokens have a maximum lifetime of 180 days from authorization"; refresh tokens rotate and reusing an old one can revoke the whole grant; `invalid_grant` means sign in again. "An MCP access token works only with Notion MCP." https://developers.notion.com/guides/mcp/build-mcp-client.md
- **MCP tokens (no browser sign-in):** "A workspace owner can create an MCP token with **New MCP token** in the Developer portal", sent as a bearer token. Business and Enterprise only. https://developers.notion.com/guides/mcp/get-started-with-mcp
- **Permissions:** "Notion MCP continues to respect all existing Notion permissions"; it acts as the signed-in user, not a shared bot. Workspace guests cannot connect. https://www.notion.com/help/notion-mcp and https://developers.notion.com/guides/mcp/get-started-with-mcp
- **Tools relevant here** (71 listed in total; "The tools available to you depend on your connection, permissions, and workspace plan"; `notion-get-tool-access` reports them): `notion-search`, `notion-fetch`, `notion-query-data-sources`, `notion-create-pages`, `notion-update-page`, `notion-get-self`. https://developers.notion.com/guides/mcp/tools-faqs.md
- **`notion-query-data-sources`** has three modes: SQL, rows (one data source, `limit` default 50, maximum 100, no cursor) and saved view. View mode works on every plan with no quota. SQL is unlimited on Business and Enterprise with Notion AI; "Other plans share a per-workspace usage limit for single-data-source SQL", and rows mode draws on the same allowance. Multi-source queries need Business or Enterprise with Notion AI. https://developers.notion.com/guides/mcp/tools-databases-reference.md
- **Open-source local server** (`makenotion/notion-mcp-server`): the README says it "is no longer actively maintained or supported", "We may sunset this local MCP server repository in the future", and recommends the hosted server. It used an internal token (`NOTION_TOKEN`), stdio or Streamable HTTP, and 22 tools. https://github.com/makenotion/notion-mcp-server. Notion's guide calls it a last resort. https://developers.notion.com/guides/mcp/get-started-with-mcp

Not confirmed: the size of the shared rows/SQL allowance on Free and Plus; whether a headless server (a hosted agent with no browser) can keep an OAuth grant alive for longer than the 180-day refresh-token ceiling (the guide implies a fresh sign-in at least that often); the GA or beta status of the hosted server, which no page states.

## 5. Cost

- **No API or MCP fee is documented** on the request-limits, authorization, MCP or help pages read. Plan changes what is allowed, not what a call costs.
- **Plan prices** (per seat per month, USD): Free 0, Plus 10, Business 20, Enterprise custom. https://www.notion.com/pricing. The pricing page lists "Public API" and "Webhooks" rows, but the per-plan marks did not come through when fetched, so which plans tick that row was not confirmed there. The developer docs do give Free-plan rules for PATs and rate limits, which means the API is usable on Free.
- **Free workspace block limit:** Free workspaces with more than one member are capped at 1,000 lifetime blocks; after a three-day grace period, writes that create blocks fail with 403 `restricted_resource`. Paid plans and **single-member Free workspaces** are unlimited; PATs and installable OAuth connections are exempt; "Notion MCP follows a separate enforcement policy." https://developers.notion.com/reference/workspace-block-limits.md. The request-limits page dates this to 8 September 2026.
- **What only paid plans add:** the higher rate limit (Business, Enterprise), MCP tokens (Business, Enterprise), unlimited MCP SQL and multi-source queries (Business, Enterprise with Notion AI). Sources as above.

## 6. What was not checked

- The owner's own Notion plan, member count and task database shape (property names, status options).
- Webhooks (`https://developers.notion.com/reference/webhooks.md`) for being told when a task changes; out of scope for reading and adding.
- Retrieve-page and property-item endpoints in detail, and pagination of long property values.
- Whether Microsoft Foundry's MCP tool or Toolbox can complete Notion's OAuth with PKCE and dynamic registration; that is a Foundry question.
