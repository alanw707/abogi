# Scheduled runs on Foundry

Type: research
Status: resolved

## Question

What does Microsoft Foundry offer today for running a hosted agent on a schedule or on an event without the owner's PC (the original plan called these Routines)? What is it called now, is it generally available, how is it set up for a hosted agent, and what would a run every 10 to 15 minutes with a small model cost against a ceiling of about 50 US dollars a month? Name the cheapest Azure alternatives too (Container Apps jobs, Functions timer, Logic Apps).

## Answer

Foundry Routines exist and can call a hosted agent on a cron schedule (five-minute minimum). They have no charge of their own that could be found; the cost is the hosted agent's session compute plus model tokens. A session bills until its idle timeout (default 15 minutes), so polling every 10 to 15 minutes at the default costs about 45 to 72 US dollars a month in compute alone. With the timeout at its 2-minute minimum, a 15-minute cadence on a small model is roughly 11 to 18 dollars a month. Azure timers (Container Apps job, Functions, Logic Apps) cost under 2 dollars a month but only replace the trigger. A routine run marked "completed" means the request was accepted, not that the work finished. Estimates rest on unmeasured token and run-length assumptions.

Detail and sources: [research/03-scheduled-runs-on-foundry.md](../research/03-scheduled-runs-on-foundry.md)
