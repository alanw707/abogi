# Privacy

Abogi is a personal assistant that one person runs for themselves. There is no service to sign up for and no other users: whoever deploys Abogi is its only user, and the Google sign-in it asks for is that person's own.

## What Abogi reads from Google

With the owner's sign-in, Abogi asks Google for:

- **Calendar:** the list of calendars, free/busy times, and events, which it reads and, after the owner approves, creates or changes.
- **Gmail:** messages, which it reads, and drafts, which it writes. It sends a draft only after the owner approves it.

## Where that data goes

- The Google sign-in is stored in the owner's own Azure Key Vault, and on the owner's own computer when they sign in there.
- To answer the owner, Abogi passes what it read to a language model in the owner's own Microsoft Foundry project. Nothing is sent anywhere else.
- Nothing is sold, shared, or used for advertising. No one but the owner sees it.
- The owner's history and profile stay in the owner's Key Vault and on the owner's computer, never in this repository.

Abogi's use of information received from Google APIs adheres to the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including the Limited Use requirements.

## Stopping it

The owner can remove Abogi's access at any time at [myaccount.google.com/permissions](https://myaccount.google.com/permissions), and delete the stored sign-in from their Key Vault.

## Contact

Open an issue in this repository.
