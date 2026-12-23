# Dellivery NDR Rescue

When a courier can't deliver a cash-on-delivery parcel, the parcel often goes back to the seller and everyone loses money. An "NDR" is the courier's report of that failed delivery.

This project is a chat agent that contacts the customer soon after a failed delivery, fixes the problem in their own language, and writes the result back to Dellivery's delivery system (the TMS).

**Status:** being built, one step at a time. Each commit is one finished step.

## Try it

Open [ndr-rescue-agent.vercel.app](https://ndr-rescue-agent.vercel.app), start a test chat and write what a customer would write, in English, Hinglish, Hindi or Tamil: ask for another day, give a new address, pay online, send the parcel back, or say STOP. What you agree to is saved in the TMS sandbox.

## How it fits together

<a href="docs/map/whole-journey-light.png">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/map/whole-journey-dark.png">
  <img alt="The whole journey: people and systems outside, the 11 boxes of our agent, and what they ask each other" src="docs/map/whole-journey-light.png">
</picture>
</a>

**[Open the clickable map](https://jagjotsingh244-source.github.io/dellivery-ndr-rescue-agent/)** in your browser, with nothing to install. Point at a box and click the small magnifier to see what's inside it.

*Click the picture to see it full size.* Everything inside the dashed frame is our agent. The blue boxes do the work, and the two grey ones, Foundation and Proof, support them. The grey boxes outside the frame are people and other systems. Each arrow starts at the one who asks, and the words on it say what is asked for or handed over.

The AI only reads messages. Our own code makes every decision.

This is the full design. It is being built step by step, and the [full map](docs/map/README.md) shows in green what is built so far.

### How the boxes connect

This is one chat, from start to finish:

1. **A case opens.** Intake asks the TMS client "any new failed deliveries?" and hands each new case to Conversation. In a test, the judges' test script plays the customer, and Channels asks Intake to open a test case.
2. **The customer writes.** Channels takes the message to Conversation and brings the reply back.
3. **We work out what they said.** Conversation asks Understand. It hides personal data, asks the AI model about the rest, and gives back plain facts, such as "they want tomorrow morning".
4. **We pick the next step.** Conversation asks Decide "what should we do?" For a new address, Decide first asks the TMS client "is this pincode served?"
5. **We book it once.** When the customer says yes, Conversation tells Write-back. Write-back saves a ticket number in Timeline first, then sends the booking with that number. If the TMS's answer gets lost, it tries again with the same number, so nothing is booked twice.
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
- **Voice call:** Calls customers who ignored the reminder. Bonus.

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
- **Suggest an answer:** Every question offers an answer that a plain 'yes' accepts.
- **Two requests in one message:** 'I'll pay online, bring it tomorrow' is two jobs. Does both.
- **Read back, then write:** Repeats the whole decision. Nothing is written until the customer says yes.
- **Change of mind:** A new wish after a booking counts as a new decision.
- **One reminder:** No reply: remind once, then pass the case to the desk.
- **Stay on track, or close politely:** Off-topic: back to the delivery. Abuse: no argument, share the desk contact, write nothing.
- **Hand over to a person:** The desk can take any chat. The agent stays silent until they hand it back.

</details>

**Understand.** Turns a message into facts. *Main rule:* the AI never sees a phone number, a name or an address.

<details>
<summary>What's inside Understand: 7 parts</summary>

- **STOP check:** Runs first. Only a message that is exactly 'stop', in any of the four languages, counts here. The AI reads the rest.
- **Read the address ourselves:** Our own code finds the house number, landmark and pincode. If it can't, it asks for one piece at a time.
- **Hide personal data:** Takes out phone numbers, names and addresses before the AI sees the text.
- **Spot the language:** English, Hinglish, Hindi or Tamil, also when typed in English letters. Follows the customer if they switch.
- **Ask the AI:** Gets three things only: what they want, which day, which slot. 'Stop messaging me' is one of the wants.
- **Check the AI's answer:** Accepts known values only. If the AI is down, slow or gives a bad answer, try once more, then pass the chat to a person.
- **Count the cost:** Adds up the rupees for each chat. At the daily limit, a person takes over.

</details>

**Decide.** Checks the rules and picks the reply. *Main rule:* our code decides, never the AI.

<details>
<summary>What's inside Decide: 7 parts</summary>

- **What's allowed:** Each failure reason and each brand has its own list of allowed actions.
- **Dates and slots:** Today to 3 days ahead, no Sundays, and no slot that has already passed.
- **Pincode check first:** Asks the TMS if the area is served before saving an address, and works out the city.
- **Returns:** If they don't want it, ask once, then mark it as a return. Nothing can be booked after that.
- **A fix still needs a slot:** A new address or a switch to prepaid leaves no delivery date, so ask for one. Prepaid also sends the payment link.
- **Never promise money:** No refunds, discounts or free delivery, whatever the customer writes.
- **Approved replies:** Every message comes from a checked list, in four languages and the brand's tone.

</details>

**Write-back.** Books each decision once, never twice. *Main rule:* one ticket number per decision. Every retry reuses it.

<details>
<summary>What's inside Write-back: 5 parts</summary>

- **Right order:** Address before slot, and booking before STOP, because the TMS refuses bookings after an opt-out.
- **One ticket per decision:** Every retry reuses the ticket number, so nothing is booked twice. A new decision gets a new one.
- **Save before sending:** A restart in the middle can't lose a booking or repeat it.
- **Compare the answer:** The TMS can say OK and still keep the old slot, so check that it did what we asked.
- **Give up safely:** After the last retry, pass it to the desk with the reason, and tell the customer the truth.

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

- **Live list:** Every case, with filters. The ones that need a person come first.
- **Chat and timeline:** The conversation next to every step the agent took, with take over and reply.
- **New test shipment:** One button makes a fresh failed delivery in any language.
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
