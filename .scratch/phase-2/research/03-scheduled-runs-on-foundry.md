# Scheduled runs on Foundry

Research for [issue 03](../issues/03-scheduled-runs-on-foundry.md). Sources read on 2026-11-29. Prices are US dollars, East US 2 retail (pay-as-you-go), from the Azure Retail Prices API; other regions run about 10 to 20 percent higher.

## Answer

Foundry has this, and it is still called **Routines** (Foundry Agent Service). Microsoft announced it generally available on 2026-09-24. A routine is one trigger (one-shot timer, cron schedule with a five-minute minimum, GitHub issue, Teams message) plus one action: invoke a prompt or hosted agent through Responses or Invocations. Routines carry no meter of their own that I could find; the cost is the hosted agent's session compute plus model tokens.

Compute is the trap. A session bills until its idle timeout (default 15 minutes), so a run every 10 to 15 minutes at the default keeps compute billed around the clock: about 45 to 72 dollars a month at the current 0.5 vCPU / 1 GiB. With the idle timeout at its 2-minute minimum, a 15-minute cadence on gpt-5-mini is about 18 dollars a month, and about 11 on gpt-5-nano. Azure timers (Container Apps job, Functions, Logic Apps) cost under 2 dollars a month but only replace the trigger.

## What Foundry offers

- **Name and scope.** "Routines in Foundry Agent Service". A routine "has one trigger and one action"; it supports prompt agents and hosted agents, not workflow agents. [Concept page](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/routines)
- **Triggers.** `timer` (once), `schedule` (five-field cron, `time_zone` as an IANA or Windows id), `github_issue`, and `custom` with the `teams` provider. "A `schedule` trigger fires at most once every five minutes. Cron expressions that resolve to a shorter interval are rejected." [How-to](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-routines)
- **Actions.** `invoke_agent_responses_api` or `invoke_agent_invocations_api`; the agent must expose the matching protocol. Optional `input` (text or JSON), and optional `conversation` (Responses) or `session_id` (Invocations) to continue an existing one. Without them each run is a new conversation. [How-to, action fields](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-routines#action-fields)
- **Identity.** Runs as the agent identity by default; "creator" identity is a create-time opt-in and cannot be changed later. [Concept page](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/routines)
- **Self-scheduling.** A hosted agent can re-invoke itself on the same conversation with the `reminder_preview` toolbox tool (delay 1 to 43,200 minutes). This tool is in preview. [Reminder tool](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/reminder-tool)

### Availability

- Microsoft's Foundry blog announced Routines generally available on 2026-09-24, with the reminder tool still in preview. [Blog post](https://devblogs.microsoft.com/foundry/from-chatbots-to-automated-assistants-routines-in-microsoft-foundry-are-now-generally-available/)
- The two Learn pages (dated 2026-10-04 and 2026-10-06) carry no preview banner. Signs that the surface is not fully settled: the Python SDK exposes routines as `client.beta.routines` (`azure-ai-projects>=2.4.0`), the .NET packages are `2.1.0-beta.4`, and the how-to says that if Routines is missing from the portal "the feature isn't enabled for your region or subscription".
- Not available in UK West, Switzerland West, Japan West, UAE North, Norway East. No customer-managed-key support. [How-to](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-routines)

### How it is set up for a hosted agent

Needs the Foundry User role on the project and an agent endpoint on `AzureRbac`/`Entra` auth. Four routes, all on the project data plane (`{project_endpoint}/routines/{name}?api-version=v1`):

- Portal: project, Routines, New routine. The portal only offers Daily or Weekly frequency, so a 10 to 15 minute cron needs one of the routes below.
- Python: `client.beta.routines.create_or_update(routine_name=..., enabled=True, triggers={"name": {"type": "schedule", "cron_expression": "*/15 * * * *", "time_zone": "UTC"}}, action={"type": "invoke_agent_responses_api", "agent_name": ..., "input": ...})`.
- REST: `PUT` the same body.
- Azure Developer CLI: `azd extension install azure.ai.routines`, then `azd ai routine create <name> --trigger recurring --cron "..." --time-zone UTC --agent-name <agent>` or `--file routine.yaml`.

Abogi's deploy script registers the agent with the `responses` protocol, so the matching action is `invoke_agent_responses_api`.

Operating it: enable/disable (`:enable`, `:disable`), manual test (`:dispatch_async`), and run history (`/routines/{name}/runs`) with status and a link to the response and trace. [How-to](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/use-routines)

### Limits

- Five-minute minimum interval; one trigger and one action per routine.
- Delivery: five attempts, exponential backoff from 5 to 60 seconds; 408, 429 and 5xx retry, other 4xx fail.
- Each attempt has a 30-second timeout. "Responses API actions run in background mode. The 30-second timeout covers acceptance of the background request and creation of the response, not completion of the agent's work."
- "A successful run means the downstream API accepted the dispatch request. It doesn't guarantee that asynchronous work started by the agent has completed." So a routine run marked completed does not prove the check ran to the end; the agent's own trace does.
- Hosted agent sessions: idle timeout 120 to 14,400 seconds per agent version, default 900; 1,000 to 5,000 concurrent sessions per subscription per region; conversations kept 60 days in basic setup. [Sessions](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-sessions), [Limits](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions)

## Cost of a run every 10 to 15 minutes

Runs per month (730 hours): 2,920 at 15 minutes, 4,380 at 10 minutes.

### Hosted agent compute

How it bills: "Idle compute remains billable until the platform suspends the sandbox, normally after the configured idle timeout", "Allocation, not utilization, is billed", and "Stopping a session ends billing." [Hosted agents, pricing](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#pricing)

Rates: Hosted vCPU Usage 0.0994 per vCPU-hour, Hosted Memory Usage 0.0118 per GiB-hour (Retail Prices API, product "Foundry Agents", East US 2). The [pricing page](https://azure.microsoft.com/pricing/details/foundry-agent-service/) renders its numbers with script and showed none when fetched. At the deployed size of 0.5 vCPU / 1 GiB that is 0.0615 an hour, or 44.90 a month if never suspended.

Assumption: each run keeps compute active for 1 minute (cold start plus the check). Not measured.

| Session handling | Billed per run | 15-minute cadence | 10-minute cadence |
| --- | --- | --- | --- |
| Default 900 s idle timeout, new conversation each run | 16 min | 47.89 | 71.83 |
| Default idle timeout, one conversation reused | continuous | 44.90 | 44.90 |
| Idle timeout at the 120 s minimum | 3 min | 8.98 | 13.47 |
| Session stopped as soon as the run ends | 1 min | 2.99 | 4.49 |

At 0.25 vCPU / 0.5 GiB (the smallest size) every figure halves. The idle timeout is set per agent version, so shortening it also shortens how long an interactive session stays warm. A routine cannot stop a session; something else has to call `:stop`.

### Model tokens

Global Standard rates per million tokens (Retail Prices API, product "Azure OpenAI GPT5", East US 2): gpt-5-mini 0.25 input, 0.025 cached input, 2.00 output; gpt-5-nano 0.05, 0.005, 0.40. For comparison gpt-5.4-mini is 0.75 / 4.50 and gpt-5.4-nano 0.20 / 1.25.

Token assumptions (not measured against Abogi's real prompt):

- Light run: 8,000 input and 500 output tokens in total (instructions, tool definitions, profile and one or two tool results; output includes reasoning tokens).
- Heavy run: 20,000 input and 1,500 output.

No cached-input discount is assumed.

| Model and run size | Per run | 15-minute cadence | 10-minute cadence |
| --- | --- | --- | --- |
| gpt-5-mini, light | 0.0030 | 8.76 | 13.14 |
| gpt-5-mini, heavy | 0.0080 | 23.36 | 35.04 |
| gpt-5-nano, light | 0.0006 | 1.75 | 2.63 |
| gpt-5-nano, heavy | 0.0016 | 4.67 | 7.01 |

### Total through Routines (0.5 vCPU / 1 GiB)

| Setup | 15-minute cadence | 10-minute cadence |
| --- | --- | --- |
| Default idle timeout, gpt-5-mini light | 56.65 | 84.97 |
| 120 s idle timeout, gpt-5-mini light | 17.74 | 26.61 |
| 120 s idle timeout, gpt-5-mini heavy | 32.34 | 48.51 |
| 120 s idle timeout, gpt-5-nano light | 10.73 | 16.10 |

These are the scheduled runs alone. The 50-dollar ceiling also has to cover interactive use, voice, the registry and Key Vault, which this note does not measure.

## Azure alternatives that call the agent on a timer

Each of these only replaces the trigger. The hosted agent's compute and model cost above still apply once the agent is called. What they add: intervals under five minutes, waiting for the result, and calling `:stop` on the session afterwards (the "stopped as soon as the run ends" row). Assumption for the timer's own cost: 30 seconds per run at the smallest size.

| Option | Monthly cost of the timer, 15 min | 10 min | Notes |
| --- | --- | --- | --- |
| Container Apps scheduled job (Consumption, 0.25 vCPU / 0.5 GiB) | 0 inside the free grant; 0.66 at list price | 0; 0.99 | Five-field cron in UTC. Needs an environment and a container image. Jobs bill at the active rate only while running. |
| Functions timer trigger (Flex Consumption, 512 MB) | 0 inside the free grant; 1.14 at list price | 0; 1.71 | Needs a storage account (not priced here). Time-zone settings are unsupported on Flex, so cron is UTC. |
| Logic Apps Consumption (Recurrence trigger plus HTTP action) | 0.05 | 0.12 | No code or image. Two built-in executions per run; the first 4,000 a month are free. Outbound HTTP call times out at 120 seconds. |

Sources and working:

- Container Apps: 0.000024 per vCPU-second and 0.000003 per GiB-second active (Retail Prices API). Free each month per subscription: "The first 180,000 vCPU-seconds", "The first 360,000 GiB-seconds". A 15-minute cadence uses 21,900 vCPU-seconds and 43,800 GiB-seconds. [Billing](https://learn.microsoft.com/en-us/azure/container-apps/billing), [Jobs](https://learn.microsoft.com/en-us/azure/container-apps/jobs)
- Functions Flex Consumption: 0.000026 per GB-second and 0.40 per million executions on demand (Retail Prices API); free grant of "250,000 executions and 100,000 GB-s" a month. A 15-minute cadence uses 43,800 GB-seconds. The legacy Consumption plan is retired on Linux for new use and Python needs Linux, so Flex is the plan to compare. [Pricing](https://azure.microsoft.com/pricing/details/functions/), [Flex plan](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan), [Hosting options](https://learn.microsoft.com/en-us/azure/azure-functions/functions-scale)
- Logic Apps Consumption: built-in actions 0.000025 each after the first 4,000 (Retail Prices API). Triggers are billed per firing, including skipped ones. 5,840 executions a month at 15 minutes, 8,760 at 10. [Billing model](https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-pricing), [Limits](https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-limits-and-config)

The free grants are per subscription and shared with anything else running there.

## What this means for the design (inference, not from a source)

- Routines fit the original plan and need no extra Azure resource, but only with a short idle timeout or a much lower cadence. The idle timeout is per agent version, so a second agent built from the same image with a 120-second timeout would keep scheduled runs cheap without making the interactive agent colder.
- The current alert check "runs in code, not the model". A routine still starts the container, and the container's code decides whether to call the model, so the model rows above are an upper bound for a check that usually finds nothing.
- The cheapest shape overall is a timer that runs the code-only check itself (a Container Apps job or Function, free at this cadence) and calls the hosted agent only when there is something to say. That costs a second deployable and a second identity to grant access to.

## Not verified

- **Routines pricing.** No Microsoft page states that routines are free. The pricing page does not mention them and the Retail Prices API lists no routine meter under "Foundry Agents" (only hosted vCPU, hosted memory, skills execution and memory meters).
- **Hosted agents release status.** The hosted agents page has no preview banner and the limits page says "Foundry Agent Service is generally available (GA). Some sub-features are in public preview". I found no sentence stating hosted agents themselves are GA.
- **Cold start and run length.** No documented start or resume time for a hosted session, and no billing increment or minimum. The 1-minute run is a guess; measure it.
- **Background mode in Abogi's container.** Routines send Responses requests in background mode. Whether the current `azure-ai-agentserver-responses` handler accepts that as deployed was not tested.
- **Routine quotas.** No published maximum number of routines per project, run-history retention, schedule jitter, or behaviour for runs missed during an outage.
- **Token counts.** The light and heavy sizes are assumptions; the real prompt was not measured. Prompt caching across runs 10 to 15 minutes apart was not checked.
- **Logic Apps to Foundry authentication.** That the HTTP action can call the agent endpoint with a managed identity was not confirmed in this pass.
- **Region.** The project's region was not read. Prices here are East US 2; Sweden Central, for example, lists hosted vCPU at 0.10934 and memory at 0.01298.
- **Web pricing pages.** The Foundry Agent Service and Azure OpenAI pricing pages returned blank price fields to the fetcher, so every rate comes from `https://prices.azure.com/api/retail/prices` instead.
