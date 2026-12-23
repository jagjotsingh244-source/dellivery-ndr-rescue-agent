# Test report

Measured on 24 December 2026 with Google's `gemini-3.1-flash-lite`. The TMS was our own fake one, so no real parcel was touched.

Each chat is played to the end through the same two endpoints a test script uses. Then we compare what the TMS has with what the client's file expects. A chat counts as right only if everything fits: the slot, the address, online payment, the return and the STOP. It must also not be booked twice, and every message needs a reply, except after a STOP.

## The client's 300 sample chats

| Language | Ended right |
|---|---|
| English | 94 of 94 |
| Hinglish | 88 of 88 |
| Hindi | 69 of 69 |
| Tamil | 49 of 49 |
| **All** | **300 of 300** |

| What the customer wants | Ended right |
|---|---|
| Another delivery time | 97 of 97 |
| A new address | 55 of 55 |
| Pay online instead of cash | 31 of 31 |
| Send it back | 26 of 26 |
| Never replies | 21 of 21 |
| Angry, so we close politely | 20 of 20 |
| Off-topic | 18 of 18 |
| Asks for a refund or a discount | 17 of 17 |
| STOP | 15 of 15 |

## Rupees per rescue

"Rescued" means the customer agreed to a new time and the TMS saved it.

| Where | Rescued | AI cost | Per rescue |
|---|---|---|---|
| The 300 samples | 128 | ₹14.06 | **about 11 paise** |
| Test parcels on the live link | 91, and growing | about ₹5.35 | **about 6 paise** |

- The cost counts every chat, also those that were not rescued.
- 128 looks low, but most of the others were never meant to be rescued: they want a return, say STOP, or never reply. The 55 address chats end before a time is agreed.
- This is only the AI's cost. The server and real WhatsApp messages are not in it.
- Many samples use the same sentence. The test sends each different question to the AI once, so the run itself cost ₹4.82. The ₹14.06 is what 300 separate customers would cost.

## Our own harder chats: 31 of 31

An earlier run on the same day got 28 of 29. The miss was "come tomorrow evening and then stop messaging me": it holds two wishes, and the agent heard only the delivery. We then changed the AI's rule for STOP, and added a check in our own code for people who only say "stop asking me that".

We tried the new rule on 23 new messages that were never used for tuning, with real stops and lookalikes on both sides. All 23 were read right.

## What this doesn't show

- **The samples are easy, and they helped us tune the agent.** So 300 of 300 is not proof for new chats. The other tests in the [README](../README.md#results) say more about those.
- **How a chat feels.** These numbers check what was booked, not whether a reply was clear or friendly.
- **One run.** The AI can answer a little differently next time.

## Run it again

```bash
.venv/bin/python -m tests.proof.full_journey path/to/sample_conversations.jsonl
```

This one is free: a pretend AI knows the answers, so it only tests our own code. With `--real-ai` at the end it asks Google, needs a Google Cloud sign-in, and stops by itself at ₹10. The sample file is the client's, so it is not in this repo.
