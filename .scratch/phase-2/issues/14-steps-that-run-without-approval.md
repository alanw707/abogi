# Steps that run without approval

Type: grilling
Status: open
Blocked by: 08, 09, 10, 11

## Question

ADR 0004 holds every outward step for 'Abogi, approve'. Across the steps the earlier tickets propose, is there a class that may run alone (for example posting in the owner's own private channel, or sending a message to the owner's own coding session)? "Starting work on a project by name" already lets an errand read, edit, test and commit on its own branch without approval, because none of that is an outward step: say whether that line holds, and whether a push to the errand's own branch may join the class. What evaluations must pass before a step joins that class, and how is the class enforced in code?
