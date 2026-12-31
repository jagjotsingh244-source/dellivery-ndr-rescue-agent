# Dellivery NDR Rescue

When a courier can't deliver a cash-on-delivery parcel, the parcel often goes back to the seller and everyone loses money. An "NDR" is the courier's report of that failed delivery.

About 18% of these orders fail on the first try. Today Dellivery's desk reaches about 35% of those customers by phone, usually too late.

This project is a chat agent that contacts the customer soon after a failed delivery, fixes the problem in their own language, and writes the result back to Dellivery's delivery system (the TMS).

**Status:** all 60 parts are built, tested and live. The [feature status](#feature-status) shows each point of the brief.

**Read next:** [Architecture](ARCHITECTURE.md) (how it works and why) · [Discovery](docs/discovery.md) (the problem, users and goals) · [Clickable map](https://jagjotsingh244-source.github.io/dellivery-ndr-rescue-agent/floorplan/)

## Try it

**No login needed.** There are no test accounts.

1. Open [ndr-rescue-agent.vercel.app](https://ndr-rescue-agent.vercel.app).
2. Pick what went wrong and a language, and press **Start the chat**. The TMS sandbox makes a fresh failed delivery for it.
3. Write what a customer would write, in English, Hinglish, Hindi or Tamil: ask for another day, give a new address, pay online, send the parcel back, or say STOP.
4. Next to the phone you see what the agent does, step by step, and why.
5. Press **See it on the desk** to open the same delivery as Dellivery's team sees it. There you can take over the chat.

The **Team desk** shows every failed delivery, and **Results** shows the numbers.

**To see the three bonus features:**

- **Voice call:** press **Talk instead** at the top of a chat, then **Answer**. Chrome works best.
- **Pincode check:** pick "Wrong address" and send `Flat 12, Lake Road, near City Bank, 999999`. The agent says that we don't deliver there.
- **Hindi and Tamil script:** pick हिन्दी or தமிழ் at the start.

If that link doesn't open, use the [backup link](https://35-244-52-145.sslip.io).

**For a test script** (the same is behind **Script addresses** on the front page):

| Call | Send | Get back |
|---|---|---|
| `POST /api/eval/conversations` | `{"awb", "tms_api_key"}` | `{"conversation_id", "messages": [{"text"}]}` |
| `POST /api/eval/conversations/{id}/messages` | `{"text"}` | `{"messages": [{"text"}]}`, once the TMS write is finished |

After a STOP, `messages` is empty, because we never write to that customer again.

## Feature status

The list from the brief. "Live" means it works on the link above.

| Feature | Status | Where to see it |
|---|---|---|
| **M1** Discovery note | Done | [docs/discovery.md](docs/discovery.md), 2 pages |
| **M2** TMS integration: retries, rate limit, every page, no double booking | Live | [Working with the TMS](ARCHITECTURE.md#working-with-the-tms) |
| **M3** Conversation agent: an opening for each failure reason, four languages, new slot, address, prepaid, one reminder, polite closing | Live | [Try the agent](https://ndr-rescue-agent.vercel.app) |
| **M4** Write-back, and a timeline for each shipment | Live | Team desk: open a delivery, "What the agent did" |
| **M5** Ops console: list with filters, conversation, takeover, metrics (contacted, resolved, rescued %, time to resolve) | Live | [Team desk](https://ndr-rescue-agent.vercel.app/desk) and [Results](https://ndr-rescue-agent.vercel.app/results) |
| **M6** Safety: personal data hidden from the AI and logs, no promises, STOP | Live | [Personal data](ARCHITECTURE.md#2-personal-data-stays-with-us) and [STOP](ARCHITECTURE.md#stop) |
| **G1** Score on the 300 sample chats, and ₹ per rescue | Done | [Test report](docs/eval-results.md) and the Results page |
| **G2** Settings per brand: tone, allowed actions, languages | Live | Team desk: open a delivery, "Brand settings". Only Bewakoof has its own, as my example |
| **Bonus** Voice call when the reminder gets no reply | Live, in the browser | "Talk instead" in the chat starts one at once. By itself it rings only while the chat page is open. Tried by hand with a real voice, not measured |
| **Bonus** Pincode check | Live | Give a new address in the chat |
| **Bonus** Replies in Hindi and Tamil script | Live | Pick हिन्दी or தமிழ் at the start. No native speaker has checked them |

## Results

Measured on 23 and 24 December 2026, with Google's `gemini-3.1-flash-lite`. Results for each language are in the [test report](docs/eval-results.md).

| Test | Result |
|---|---|
| The client's 300 sample chats, played to the end on our fake TMS | 300 of 300 ended right |
| 30 of those on the live link, with the real TMS sandbox | 30 of 30 |
| Our own 31 harder chats, such as a change of mind after booking | 31 of 31 |
| 100 Hindi and Tamil messages the agent was never tuned on | 100 of 100 read right |
| 27 messages that are no request, such as "what time exactly?" or "nobody called me" | 27 of 27 read right |
| 22 questions about delivery rules, such as "which days do you deliver?" or "is there an extra charge?" | 22 of 22 read right |
| 200 bookings through a fake TMS that loses answers | Exactly 200 booked |
| Customers played by another AI, on the fake TMS: three rounds, with fixes in between | 92 of 100, 94 of 100, then 38 of 40 ended right |
| 20 more of them on the live link, with the real TMS sandbox | 19 of 20 ended right |
| 15 messy chats on the live link, typed one message at a time by the AI that helped build this | 15 of 15 saved in the TMS just as agreed, and nothing booked without a clear yes |
| 15 customers writing at the same second, on the live link | 15 of 15 booked, none twice. An earlier run booked only 9, because our 30 calls a minute ran out. Since then the agent tries again by itself |
| 89 chats from the live link, replayed on the new version | No rule broken, no reply said twice in a row. 58 got a booking, and 5 that went in circles now go to a person |
| Cost of reading one message | About 6 paise |
| AI cost per rescued parcel | About 21 paise on the 300 samples |

What these numbers don't show:

- **The 300 samples are easy.** They helped us tune the agent, so they are not proof for new chats.
- **The 100 messages** are 25 different ones, each in Hindi and Tamil, in their own script and in English letters. Another AI wrote them, and no native speaker has checked them. Google was too busy to answer 20 of them at first, so those were asked again.
- **The AI customers** follow a script we gave them, so a real person can still surprise the agent. Some of the misses were the test's own fault, or Google being too busy.
- **"Rescued" means** the customer agreed and the TMS accepted the slot. The sandbox can't show a real delivery.

## How it fits together

<a href="docs/map/whole-journey-light.png">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/map/whole-journey-dark.png">
  <img alt="The whole journey: people and systems outside, the 11 boxes of our agent, and what they ask each other" src="docs/map/whole-journey-light.png">
</picture>
</a>

**[Open the clickable map](https://jagjotsingh244-source.github.io/dellivery-ndr-rescue-agent/floorplan/)** in your browser, with nothing to install. It is drawn from the code and reads from left to right, so its parts have plain names instead of the 11 boxes in this picture. Click a card to read about it, double-click it to look inside, or press **Flows** to follow one customer step by step.

*Click the picture to see it full size.* Everything inside the dashed frame is our agent. The blue boxes do the work, and the two grey ones, Foundation and Proof, support them. The grey boxes outside the frame are people and other systems. Each arrow starts at the one who asks, and the words on it say what is asked for or handed over.

The AI only reads messages. It understands what a customer wants or asks, also when they ask about a rule. Our own code makes every decision, keeps every rule, and picks the sentence that explains a no.

The [full map](docs/map/README.md) has the reasons behind every part.

**Four drawings:** [the whole agent](docs/diagrams/1-how-it-works.png) · [one message, step by step](docs/diagrams/2-one-message.png) · [never book twice](docs/diagrams/3-never-book-twice.png) · [where a new address goes](docs/diagrams/4-personal-data.png)

### How the boxes connect

This is one chat, from start to finish:

1. **A case opens.** Intake asks the TMS client "any new failed deliveries?" and hands each new case to Conversation. In a test, the judges' test script plays the customer, and Channels asks Intake to open a test case.
2. **The customer writes.** Channels takes the message to Conversation and brings the reply back.
3. **We work out what they said.** Conversation asks Understand. It hides personal data, asks the AI model about the rest, and gives back plain facts, such as "they want Sunday, and they ask if there is a charge".
4. **We pick the next step.** Conversation asks Decide "what should we do?" If a day isn't allowed, Decide also gives the reason and the reply that explains it. For a new address, Decide first asks the TMS client "is this pincode served?"
5. **We book it once.** When the customer gives a clear yes, Conversation tells Write-back. Write-back saves a ticket number in Timeline first, then sends the booking with that number. If the TMS's answer gets lost, it tries again with the same number, so nothing is booked twice.
6. **Only one box talks to the TMS.** Every read and write goes through the TMS client.
7. **Every step is saved.** All boxes write to Timeline. The Dellivery desk uses the Ops console, which shows the chats from Timeline. From there a person can take over a chat and hand it back.

**Foundation** and **Proof** have no arrows because they belong to every box: one holds what all boxes share, and the other tests them.

### What's inside each box

There are 60 parts in all, and they are [checked against the brief](docs/map/brief-check.md). Click a line to open it.

**Channels.** The front door for every message. *Main rule:* one message at a time. The reply goes out only when the work is finished.

<details>
<summary>What's inside Channels: 4 parts</summary>

- **Web chat page:** Looks like WhatsApp. Each case has its own private link.
- **Judges' test door:** The two endpoints their script calls, in the exact format they asked for.
- **One message at a time:** Ignores a copy, finishes the work, then replies.
- **Voice call:** Calls customers who ignored the reminder. It rings only while their chat page is open, 30 minutes after the reminder, and only by day. They can say everything, also a new address. Bonus.

</details>

**Intake.** Finds failed deliveries and opens a case. *Main rule:* one case per failed delivery, and the chat starts within 30 minutes.

<details>
<summary>What's inside Intake: 4 parts</summary>

- **Look on a timer:** Reads the open list every few minutes, because the TMS's own alerts drop some events.
- **Skip what we know:** No second case for a shipment already seen, closed or on the STOP list.
- **Open a case:** Saves the shipment, failure reason, brand and opening language.
- **Start within 30 minutes:** Starts the chat within 30 minutes of the failed delivery, and shows the desk any that are late.

</details>

**Conversation.** The manager. Asks the other boxes for help. *Main rule:* nothing is written to the TMS until the customer says yes to it.

<details>
<summary>What's inside Conversation: 9 parts</summary>

- **Opening message:** A different first message for each of the five failure reasons. Each one ends with 'Send STOP to stop these messages'.
- **Chat stages:** Always knows which question it is on, even after a restart.
- **Suggest an answer:** Every question offers an answer that a plain 'yes' accepts. Only a clear yes books. If a day isn't possible, it lists the days that are. A time they said no to is never offered again, unless they name it themselves.
- **Two requests in one message:** 'I'll pay online, bring it tomorrow' is two jobs. Does both. If they ask something on the way, it answers that first and then asks its own question again.
- **Read back, then write:** Repeats the whole decision. Nothing is written until the customer gives a clear yes. Naming a time is not a yes yet.
- **Change of mind:** A new wish after a booking counts as a new decision.
- **One reminder:** No reply: remind once, then pass the case to the desk.
- **Stay on track, or close politely:** Off-topic: back to the delivery. Abuse: no argument, share the desk contact, write nothing.
- **Hand over to a person:** The desk can take any chat. The agent stays silent until they hand it back. When the agent is stuck, or they ask for a person, it says once that a person takes over and asks nothing more.

</details>

**Understand.** Turns a message into facts. *Main rule:* phone numbers, names and addresses are covered before the AI sees a message. [What can still slip through](ARCHITECTURE.md#known-limits)

<details>
<summary>What's inside Understand: 7 parts</summary>

- **STOP check:** Runs first. Only a message that is exactly 'stop', in any of the four languages, counts here. The AI reads the rest.
- **Read the address ourselves:** Our own code finds the house number, landmark and pincode. If it can't, it asks for one piece at a time.
- **Hide personal data:** Takes out phone numbers, names and addresses before the AI sees the text.
- **Spot the language:** English, Hinglish, Hindi or Tamil, also when typed in English letters. Follows the customer if they switch.
- **Ask the AI:** Fills in a form: everything they want or ask, which day and slot, and the times that don't suit them. It reads the message together with our last question. If that isn't clear enough, it reads it once more with the last six messages. It also spots questions, complaints and doubts, but it never writes a reply.
- **Check the AI's answer:** Accepts known values only. If the AI is down, slow or gives a bad answer, try once more, then pass the chat to a person.
- **Count the cost:** Adds up the rupees for each chat. At the daily limit, a person takes over.

</details>

**Decide.** Checks the rules and picks the reply. *Main rule:* our code decides, never the AI.

<details>
<summary>What's inside Decide: 7 parts</summary>

- **What's allowed:** Each failure reason and each brand has its own list of allowed actions.
- **Dates and slots:** Today to 3 days ahead, no Sundays, and no slot that has already passed. If the answer is no, it also says which rule is the reason.
- **Pincode check first:** Asks the TMS if the area is served before saving an address, and works out the city.
- **Returns:** If they don't want it, ask once, then mark it as a return. Nothing can be booked after that.
- **A fix still needs a slot:** A new address or a switch to prepaid leaves no delivery date, so ask for one. Prepaid also sends the payment link.
- **Never promise money:** No refunds, discounts or free delivery, whatever the customer writes.
- **Approved replies:** Every message comes from a checked list, in four languages and the brand's tone. It says why something isn't possible, tells our delivery rules, and says honestly when we don't know a rule.

</details>

**Write-back.** Books each decision once, never twice. *Main rule:* one ticket number per decision. Every retry reuses it.

<details>
<summary>What's inside Write-back: 5 parts</summary>

- **Right order:** Address before slot, and booking before STOP, because the TMS refuses bookings after an opt-out.
- **One ticket per decision:** Every retry reuses the ticket number, so nothing is booked twice. A new decision gets a new one.
- **Save before sending:** A restart in the middle can't lose a booking or repeat it.
- **Compare the answer:** The TMS can say OK and still keep the old slot, so check that it did what we asked.
- **Give up safely:** After the last retry, pass it to the desk with the reason, and tell the customer the truth. For an hour we keep trying on the side.

</details>

**TMS client.** The only door to the TMS. *Main rule:* at most 30 calls a minute with one key.

<details>
<summary>What's inside TMS client: 5 parts</summary>

- **Read every page:** 50 a page, newest last. Pages shift while we read, so read again and skip repeats.
- **Right key:** Ours, or the one that came with a test chat. Never shown or logged.
- **30 calls a minute:** One shared limit per key. Live chats go before background reading.
- **Try again, slower each time:** For errors, no answer, and 'too many calls'. Gives up after a set time.
- **Clear errors:** Turns codes like NOT_SERVICEABLE into a reason the chat can act on.

</details>

**Timeline.** The memory. Saves every step. *Main rule:* events are added, never changed or deleted.

<details>
<summary>What's inside Timeline: 5 parts</summary>

- **Mask before saving:** Events and logs never hold a full phone number or address.
- **Every step, in order:** Each event has its box, what happened and why. Nothing is changed or deleted.
- **One database file:** Cases, chats and events in a single SQLite file that survives restarts.
- **The desk's numbers:** Contacted, resolved, rescued %, time to resolve and rupees per rescue, all counted from what is saved. Rescued needs the TMS's yes, and test parcels are counted apart.
- **STOP list:** Checked before every message and call. Blocks the phone number, also in the judges' tests. Only the one phone all fresh test shipments share is blocked by shipment.

</details>

**Ops console.** The desk's screen, with a way to step in. *Main rule:* the desk can see every chat and take over any of them.

<details>
<summary>What's inside Ops console: 4 parts</summary>

- **Live list:** Every case, with a search and filters. The ones that need a person come first. The results page shows the numbers.
- **Chat and timeline:** The conversation next to every step the agent took, with take over and reply. It also shows the customer's real name, number and address, straight from the TMS. They are never saved, logged or sent to the AI.
- **New test shipment:** The front page. One button makes a fresh failed delivery in any language, and you see the chat next to what the agent does.
- **Light up the path:** Shows which boxes a real case went through, on this map.

</details>

**Foundation.** Settings, clock, shared shapes, server. *Main rule:* each of them exists once. No box keeps its own clock, settings or keys.

<details>
<summary>What's inside Foundation: 5 parts</summary>

- **Handover shapes:** The exact fields each box passes on. A wrong or missing field is stopped at once.
- **India clock:** One clock for every box. On a server set to UTC, 'tomorrow' is wrong until 5:30 AM.
- **Brand settings:** Each brand's tone, allowed actions and languages.
- **Keys and switches:** Keys come from the server's settings, never the code. The test door has an on/off switch.
- **Live server:** Always on, with a web address, HTTPS, and an alert if it goes down.

</details>

**Proof.** Shows that everything works. *Main rule:* a box isn't finished until its proof passes.

<details>
<summary>What's inside Proof: 5 parts</summary>

- **Fake TMS:** Loses answers and throws errors on purpose. In 60 writes, the real one never lost an answer.
- **Full journeys:** Plays a whole chat through the test door, then checks what the TMS ended up with.
- **Score the chats:** 300 samples plus tricky chats: how often it is right and rupees per rescue, for each AI model.
- **Leak test:** Fails if a phone number or address reaches the AI or a log.
- **Checks on every commit:** All tests run on GitHub, and the map must match the code.

</details>

## My own choices

The brief left these open, so I decided:

- **After STOP we send nothing,** not even a goodbye. The samples confirm the opt-out once, but the brief says never message again.
- **STOP blocks the phone number,** so it also counts for the customer's next parcel. All fresh sandbox shipments share one phone, so for that phone we block only the shipment.
- **Slots start** at 9 AM, 12 PM and 4 PM.
- **The one reminder** goes out after an hour without a reply, between 9 AM and 9 PM. An hour later the desk gets the case.
- **Test parcels are counted apart,** so they can't make the real rescue number look better.
- **Left out on purpose:** real WhatsApp, our own AI model, and logins for the desk. The reasons are in [Discovery](docs/discovery.md).

## AI usage log

**In the product,** the AI only reads messages. It fills in a form with what the customer wants or asks. It never decides, never writes a reply, and never sees a phone number, name or address that we could find.

**While building,** an AI assistant wrote most of the code and the tests. Before the code for a part was written, I explained in my own words what it does, why, how it can fail and what it needs. Those answers are on the [map](docs/map/README.md).

| Date | What AI was used for |
|---|---|
| 22 Dec | Drawing the map of 11 boxes and 60 parts with me, and checking it against the brief. The first code: server, clock and settings |
| 23 Dec | Code and tests for most of the 60 parts. Writing and checking the Hindi, Hinglish and Tamil sentences. Comparing three AI models. Writing 100 test messages and playing customers |
| 24 Dec | Reading the test chats and improving the replies. Rebuilding the website. Taking a new address on the voice call. Checking the whole project against the brief |
| 27 Dec | Drawing the four sketches from the map and the code |
| 31 Dec | Drawing the clickable map from the code |

**What went wrong, and how we noticed.** Most of these were the AI's mistakes.

| Date | What went wrong | How it was noticed | The fix |
|---|---|---|---|
| 22 Dec | Vercel ran its own second copy of the agent, instead of passing visitors on to our server | We sent a marked visit through each link, and our server got only one | Corrected the setting in Vercel |
| 23 Dec | We expected a changed slot to keep its ticket number | A test on the real TMS: it said OK and kept the old slot | A new decision gets a new ticket |
| 23 Dec | Three AI tests at the same time made Google refuse us, and the sample score fell to 117 of 300 | Every miss was a missing reply, not a wrong one | Wait 1, 2 and 4 seconds before asking again |
| 23 Dec | The voice call would have rung for a customer who had already answered | A test written before the code | Check for an answer first |
| 23 Dec | Right after a restart, the live check failed | Two quick restarts made it happen again: we forget our count of TMS calls, but the TMS doesn't | Wait a minute before the first look at the list |
| 24 Dec | "ok what days do you come" was booked, although the customer only asked something | We chatted with the agent and read every reply | Our own code looks for a question, and such a message never books |
| 24 Dec | An address without commas could mix up the house and the landmark | A last check with addresses typed without commas | The agent asks for each part again |

## Where to find the code

Almost every part is one file, and its test has the same name.

| Folder | What's in it |
|---|---|
| `app/<box>/` | The code, one folder for each box |
| `app/main.py` | Connects the boxes. No rules live here |
| `tests/<box>/` | The tests of each box |
| `tests/links/` | Tests for parts in different boxes that must fit together |
| `tests/proof/` | The fake TMS, the whole chats and the leak test |
| `docs/map/` | The map, with the reasons for every part |
| `deploy/` | The scripts for the live server |
| `.github/` | The checks on every commit |

Start with [`app/conversation/stages.py`](app/conversation/stages.py), which leads a chat from one question to the next.

## Run it yourself

You need Python 3.12 or newer and a TMS sandbox key.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The tests need no key and never call the real TMS or the real AI. To start the agent, copy the example settings, put your key in `.env`, and start it:

```bash
cp .env.example .env
set -a; . ./.env; set +a
.venv/bin/uvicorn app.main:app
```

Then open `http://127.0.0.1:8000`. On your own computer the AI is not connected, because only our server has the Google identity for it. An exact STOP and a plain yes still work. Every other message waits for a person at the desk.

| Setting | What it does |
|---|---|
| `TMS_API_KEY` | The sandbox key. Without it the agent refuses to start |
| `TEST_DOOR` | `on` or `off`: the two endpoints for a test script |
| `TIMER` | `off` stops the regular look for new failed deliveries. Normally on |
| `AI_MODEL` | Which Google model reads the messages |
| `AI_DAILY_RUPEES` | At this much in one day, a person takes over from the AI. Normally 500 |
| `SHARED_TEST_PHONE` | The one phone all fresh sandbox shipments share |

The scripts for the server are in `deploy/`.

## Design

The pages are plain HTML and CSS, without a framework. The icons are from [Lucide](https://lucide.dev) (ISC licence), and the letters are [Inter](https://github.com/rsms/inter) (Open Font Licence). The style, with soft white cards and coloured dots, follows screenshots of a hiring dashboard. No code was copied from it.
