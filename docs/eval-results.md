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
| The 300 samples | 128 | ₹26.90 | **about 21 paise** |

- The cost counts every chat, also those that were not rescued.
- 128 looks low, but most of the others were never meant to be rescued: they want a return, say STOP, or never reply. The 55 address chats end before a time is agreed.
- It was 11 paise before 24 December. Now the AI also passes on what people say besides a request, so its instructions are longer. An unclear message is read a second time, with the messages before it.
- This is only the AI's cost. The server and real WhatsApp messages are not in it.
- Many samples use the same sentence. The test sends each different question to the AI once, so the run itself, with our own 31 chats, cost ₹9.68. The ₹26.90 is what 300 separate customers would cost.

## Our own harder chats: 31 of 31

An earlier run on the same day got 28 of 29. The miss was "come tomorrow evening and then stop messaging me": it holds two wishes, and the agent heard only the delivery. We then changed the AI's rule for STOP, and added a check in our own code for people who only say "stop asking me that".

We tried the new rule on 23 new messages that were never used for tuning, with real stops and lookalikes on both sides. All 23 were read right.

## Only a clear yes books

On 24 December we chatted with the agent the way real people type, and found what the scores had missed. "Come at Friday night", said twice, was booked without any yes. "What time exactly?" and "nobody called me!!" got no answer.

- Now only a clear yes books. Naming a time, "ok but when?" and "ok, I'll tell you later" don't.
- The agent answers what people say besides a request: the hour, a complaint, thanks, "next week", "cash only", "my address is right", "leave it with the guard".
- It doesn't offer a time again that they have just turned down.
- 27 new messages of this kind, never used for tuning: 27 of 27 read right.

## Questions about the rules

The agent tells the rules it knows: which days we deliver, how far ahead, and that the time can still be changed. When a day isn't possible, it lists the days that are. For a rule the client never gave us, such as an extra charge or a refund date, it says "we don't know that" and names the brand to ask. It never guesses.

- 22 questions about rules, in four languages: 22 of 22 read right. Earlier runs missed a Tamil message in English letters, "apram time maatha mudiyuma?" ("can I change the time later?"), so it can go wrong again. Then the agent takes it as a wish for another time and asks again, and nothing wrong is booked. We changed the wording of the rules while testing on this list, so it is not proof for new questions.
- The first wording made the agent worse at STOP, and it read a Tamil "yes, ok" as a no. The old lists of messages caught both before the release. Our own code now reads "yes, ok" without the AI.

## Real chats, replayed

The scores were good, but chatting with the agent did not feel good. So on 24 December we read every chat on the desk. The agent broke no rule, but it offered a time again that somebody had just refused, didn't explain why it can't come at night, and asked the same question over and over.

We changed the agent and played 89 different chats again on the fake TMS, with the real AI:

| | Before | After |
|---|---|---|
| Rules broken | 0 | 0 |
| The same reply twice in a row | 14 | 0 |
| Chats with a booking | 57 | 58 |
| Stuck, and handed to a person | 0 | 5 |

- When a person is needed, the agent says so once and asks nothing more. A STOP still works.
- The AI may read the last six messages to understand an unclear one. In the first version this made it too quick: it took "come Friday morning" as a yes. So a yes, a STOP, a return and paying online now count only if the message says it by itself.
- We changed the agent while reading these chats, so they are not proof for new ones. The customers' answers were also typed for the old replies.
- Later that day another chat showed the Sunday message twice in three replies. The agent now says why a day isn't possible once, and again only when the customer names that day again.
- While testing that fix, "ok what days do you come" was booked. The AI saw a yes and a question in it, and our code let the yes through, because the rules had just been explained. Now our code looks for a question itself, and a message like that never books. A clear yes with a question after it, "ok fine. Can I change it later?", still does.

## A new address on a call

We played eight whole calls with the real AI and the fake TMS, in English, Hinglish, Hindi and Tamil. What a browser would have heard went in as text, such as "five six double zero three four".

- In six calls the new address was read back, saved after a yes, and a delivery was booked. In the other two the customer said STOP before a time was agreed, and the agent went silent.
- No part of a new address reached the AI or our records.
- A Hindi call on the live link failed at first. The browser writes "yes" as "हां", and our code hid that word as a part of the address. 16 short words like it were hidden there, also in the chat. Now a test checks every yes and no that we know.
- This doesn't show how well a browser hears a real voice. Names of streets are hard, so nothing is saved before the customer says yes to the whole address.

## What this doesn't show

- **The samples are easy, and they helped us tune the agent.** So 300 of 300 is not proof for new chats. The other tests in the [README](../README.md#results) say more about those.
- **How a chat feels.** These numbers check what was booked, not whether a reply was clear or friendly.
- **One run.** The AI can answer a little differently next time.

## Run it again

```bash
.venv/bin/python -m tests.proof.full_journey path/to/sample_conversations.jsonl
```

This one is free: a pretend AI knows the answers, so it only tests our own code. With `--real-ai` at the end it asks Google, needs a Google Cloud sign-in, and stops by itself at ₹14. The sample file is the client's, so it is not in this repo.
