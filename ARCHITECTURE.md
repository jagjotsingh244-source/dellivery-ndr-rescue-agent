# Architecture

How the agent works, why it is built this way, and what I would change for a real rollout. The [README](README.md) shows the 11 boxes and what's inside each one. The [clickable map](https://jagjotsingh244-source.github.io/dellivery-ndr-rescue-agent/floorplan/) follows one parcel through the code, step by step. The [design map](docs/map/README.md) has the reasons for every part.

**Go to:** [Diagram](#diagram) · [Main decisions](#the-main-decisions) · [Trade-offs](#trade-offs) · [Data model](#data-model) · [Known limits](#known-limits)

## In one minute

- One Python program (FastAPI) on one small Google Cloud server, with one SQLite file for its records.
- The AI reads a customer's message and fills in a small form: what they want or ask, which day, which slot. That is all it does.
- Our own code makes every decision, picks every reply from a checked list, and writes to the TMS.
- Every write is saved with its own ticket number before it is sent, so nothing is booked twice.
- Every step is saved with its reason, so the desk can see why something happened.

## Diagram

<a href="docs/map/whole-journey-light.png">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/map/whole-journey-dark.png">
  <img alt="The 11 boxes of the agent, the people and systems outside, and what they ask each other" src="docs/map/whole-journey-light.png">
</picture>
</a>

Everything inside the dashed frame is our agent. Each arrow starts at the one who asks. Two small arrows are left out, to keep it readable: the Ops console also asks the TMS client for a new test shipment, and for a customer's details when someone opens a delivery.

### The same boxes as a sketch

It shows the main handovers. The [full map](docs/map/README.md) has the smaller links too.

<a href="docs/diagrams/1-how-it-works.png"><img alt="All 16 boxes and the 19 arrows between them" src="docs/diagrams/1-how-it-works.png" width="720"></a>

### One message, step by step

<a href="docs/diagrams/2-one-message.png"><img alt="From the customer's message to the booking, step by step" src="docs/diagrams/2-one-message.png" width="720"></a>

### What happens when a customer says yes

```mermaid
sequenceDiagram
    participant C as Customer
    participant A as Our code
    participant G as AI model
    participant F as Our file
    participant T as TMS
    C->>A: "yes, that works for me"
    A->>A: Is it exactly STOP? No
    A->>A: Cover names, phones and addresses
    A->>F: Save the covered message
    A->>G: Covered message, our question, a calendar
    G-->>A: wants: yes
    A->>A: Is the form valid? Is the slot allowed?
    A->>F: Save the booking and its ticket
    A->>T: Send the booking with the ticket
    T--xA: The answer gets lost
    A->>T: Send it again, same ticket
    T-->>A: OK, tomorrow morning
    A->>A: Is that what we asked for?
    A->>F: Save "done"
    A-->>C: "Your delivery is booked for tomorrow morning"
```

A plain "yes" or "haan" is even simpler: our own code reads it, without the AI.

The customer hears "booked" only after the TMS's answer matches what we asked for. The judges' endpoints work the same way: they reply when the write is finished.

## The main decisions

### 1. The AI reads, code decides

"Kal office ke baad aana" becomes "tomorrow, evening". From there it is ordinary code. So nobody can talk the agent into a refund, because it has no sentence that promises one.

The AI's answer has to fit a fixed form. A value we don't know, or a day that is over, is refused, and the AI gets one more try. If it still fails, a person reads the message. The agent sends nothing in the meantime, because the message could be a STOP.

**The AI understands more than requests.** The form also has boxes for "asks what time", "asks about our rules", "isn't sure yet", "complains", "wants us at night" and eight more. These never change anything in the TMS. They only choose which approved sentence comes first.

| The customer writes | The AI fills in | Our code does |
|---|---|---|
| "Sunday is my only day off, come then" | wants Sunday | Says that we don't deliver on Sundays, and lists the days that are free |
| "Which days do you come?" | asks about our rules | Tells the rules it knows |
| "Is there an extra charge?" | asks something only the brand knows | Says that we don't know, and names the brand to ask |
| "ok, I'll tell you later" | isn't sure yet | Books nothing |

So the agent can explain a no, but nobody can talk it into a yes. The rule and the sentence are both in our code.

**Unclear messages get a second look.** "That day is fine" means nothing alone, so the AI reads such a message once more, with the last six messages, all covered. But older messages may never make something happen. A yes, a STOP, a return and paying online count only when this message says it by itself.

**When the agent is stuck, a person takes over.** That happens after three tries at the same question, a third wrong pincode, when none of our times suits them, or when they ask for a person. The agent says it once, asks nothing more and books nothing. A STOP still works.

### 2. Personal data stays with us

<a href="docs/diagrams/4-personal-data.png"><img alt="A new address goes to the TMS through our own code, and the AI only gets the covered text" src="docs/diagrams/4-personal-data.png" width="720"></a>

Before the AI sees a message, our code covers phone numbers, names and addresses. It uses what the TMS knows about this customer, plus general patterns. If it isn't sure, it covers the word. Our own file gets the same covered text.

Our code reads a new address itself. It waits in our file only until the TMS has it, and is then wiped. The customer's name, phone and address are kept only in memory.

If our code can't find the house number, landmark or pincode, the agent asks for that one part. If they run together without commas, so we can't tell the house from the landmark, it keeps nothing it isn't sure of and asks for each part again.

### 3. One ticket per decision

<a href="docs/diagrams/3-never-book-twice.png"><img alt="A booking is saved with its ticket, sent, tried again with the same ticket, and compared" src="docs/diagrams/3-never-book-twice.png" width="720"></a>

The TMS ignores a write when it already knows its ticket number (the `Idempotency-Key` header). This gives three rules:

| What happened | Ticket |
|---|---|
| We try the same booking again | The same one |
| The customer picks another slot | A new one |
| The server restarts in the middle | The same one, because it was saved first |

A changed slot needs a new ticket because of a trap in the TMS: with an old ticket and a new slot it says OK and keeps the **old** slot. For the same reason, we compare its answer with what we asked for.

### 4. A plain "yes" is enough to book

The agent always offers a time: "Shall we come tomorrow morning?" Only a new address has to be typed or said. A "yes" only counts for the question the customer was looking at when they wrote it. Only a clear yes books: naming a time, or "ok, but when?", gets an answer and the question again.

### 5. One server, one file

It is small enough to explain line by line. The timer runs all day, and the disk keeps the records.

## Trade-offs

| What I chose | What I gained | What I gave up |
|---|---|---|
| The AI only fills in a form, and every reply is ready-made | Nobody can talk the agent into a promise | Free-flowing replies |
| Our own code reads a new address | The address never reaches the AI | The AI's help with messy addresses |
| Only a clear yes books | No booking that the customer didn't agree to | Sometimes the customer has to answer one more question |
| A person takes over when the agent is stuck | No guessing, and no endless loop | Those customers wait for the desk |
| We read the TMS's list ourselves, and don't use its webhooks | A lost alert can't lose a customer | Speed: a new failure can wait up to 13 minutes |
| After a STOP we are silent | The rule in the brief is always kept | A last message that confirms the STOP |
| The browser speaks and listens on the voice call | It costs nothing and needs no phone number | A real phone call |
| One server and one SQLite file | Small enough to explain line by line | Running on many servers. See [For a real rollout](#for-a-real-rollout) |

## Working with the TMS

All calls go through one box, the TMS client.

| Problem | What we do |
|---|---|
| 30 calls a minute per key | We count our own calls. Background reading may use 20, so 10 are always left for live chats |
| Errors, no answer, "too many calls" | Try again after 0.5, 1, 2, 4 seconds, for 25 seconds at most in a live chat |
| A real no, such as "pincode not served" | Don't try again. The customer gets the reason and the next question |
| Pages shift while we read the open list | Read the list again until a full look finds nobody new |
| Webhooks get lost | We don't use them. We read the open list with 5 minutes between looks |
| Still no answer after 25 seconds | The customer hears that it isn't confirmed, and the desk gets the case with the reason. For an hour we try again by ourselves, with the same ticket and longer waits each time. We stop if the customer writes something else or a person takes over |

**Order of writes:** address, prepaid, slot, and STOP last, because the TMS refuses bookings after an opt-out. A return is sent without a booking, because the TMS would accept both.

## STOP

1. A message that is exactly "stop", in any of the four languages, is caught by our own code. It works even when the AI is down.
2. Any other wording, such as "mujhe message mat bhejo", is read by the AI.
3. The customer goes on our own STOP list first, and then we tell the TMS. If the TMS is down, we are still silent.
4. The list is checked before every message, reminder and call. It holds a scrambled label of the phone number, never the number.

After a STOP we send nothing at all, not even a goodbye. The sample chats confirm the opt-out once, but the brief says a customer who says STOP must not be messaged again. I followed the brief.

**One exception:** all fresh test shipments in the sandbox share one phone number. For that number we block only the shipment, or one STOP would silence every later test.

## Data model

One SQLite file with eight tables. Everything belongs to a case, which is one failed delivery.

```mermaid
erDiagram
    cases ||--o{ messages : "chat"
    cases ||--o{ writes : "sent to the TMS"
    cases ||--o{ ai_calls : "cost"
    cases }|--o{ events : "steps, by shipment number"
    cases ||--o| judge_keys : "key of a test chat"
    cases ||--o| stop_labels : "whose chat it is"
    stop_labels }o--o| stop_list : "after a STOP"
    cases {
        string id
        string awb
        string reason
        string language
        string question
        string booked_day
        string booked_slot
    }
    writes {
        string action
        string ticket
        string state
    }
    events {
        string box
        string what
        string why
    }
```

The picture shows only the main columns. `awb` is the shipment number. A parcel that fails twice has two cases, and both share the same steps.

| Table | What it holds |
|---|---|
| `cases` | One failed delivery: reason, brand, language, the open question, the booked slot |
| `messages` | The chat, with private parts covered |
| `events` | Every step: which box, what happened, why. The database itself refuses to change or delete one |
| `writes` | Every write to the TMS, with its ticket and whether it is waiting, done or given up |
| `ai_calls` | What each AI call cost |
| `stop_list`, `stop_labels` | Who said STOP, as scrambled labels |
| `judge_keys` | The key that came with a test chat, so the chat survives a restart. Never shown or logged |

## When something breaks

| What breaks | What the customer sees | What happens |
|---|---|---|
| The TMS loses an answer | Nothing unusual | Same ticket again |
| The TMS is down | "Not confirmed", never "booked". If it works later, they hear that too | The desk gets the case, and we keep trying for an hour |
| The AI is down or too slow | Nothing for now | A plain yes and an exact STOP still work. A person reads everything else |
| The daily AI limit is reached (₹500 unless changed) | Nothing for now | The same: only a plain yes and an exact STOP work without a person |
| Our server restarts | Nothing unusual, or the answer comes a bit later | Unfinished writes go out again with the same ticket. If the slot has passed meanwhile, the desk checks |
| The customer sends "yes" twice | One booking | A copy gets the same answer and does no work |
| Two people at the desk open the same chat | One answer | Only the first one can take it |

## How it is tested

- **On every push,** GitHub runs all tests and checks that every part on the map has code and a test. Parts in different boxes that must fit together have a shared test.
- **A fake TMS** loses answers and fails on purpose. 200 bookings through it end as exactly 200.
- **The leak test** fails if a phone number or address reaches the AI or our records.
- **Whole chats** go in through the judges' endpoints. Then we check what the TMS ended up with, not how nice the reply sounds.
- **After every release,** one script plays a chat on the live link and checks the real TMS.

The results are in the [README](README.md#results).

## Live setup

```
Browser or test script
   → ndr-rescue-agent.vercel.app   passes everything on, runs none of our code
   → Caddy                         HTTPS
   → FastAPI program               restarts by itself after a crash
   → SQLite file                   on the server's disk, never touched by a release
```

The TMS key is in a settings file that only the server's admin can read. There is no AI key: the server has its own Google identity, which may only ask the AI and nothing else.

## Known limits

- **It must run as one program.** The call counter, the "one message at a time" line and an address that isn't confirmed yet are in memory. A second copy would not know about them.
- **After a restart** an address that was not confirmed yet has to be asked for again.
- **The console has no login.** Anyone with the link can open it, and each delivery shows the customer's real name, number and address, because the desk team needs them. They come from the TMS when the page opens, and are never saved, logged or sent to the AI. A real rollout needs logins first.
- **Ten cities.** The TMS wants a city with each address. We work it out from the pincode, for the ten cities in the client's data. Others go to the desk.
- **Covering personal data isn't perfect.** Another person's name or address, with no usual hint word near it, can still get through.
- **The voice call uses the browser's own speech tools,** which may send the sound to the browser's maker, also when somebody says a new address. The page says so before the call, and typing it in the chat is always possible. Where the phone can turn voice into text or read aloud by itself, we use that. Our own AI still never sees the address: our code covers it first, as in the chat.
- **No native speaker has checked** the Hindi and Tamil sentences or listened to the voices.

## For a real rollout

This is a pilot for one client. For 2,000 brands I would change:

1. **SQLite to Postgres, and the timer to a queue,** so many servers can share the work. The ticket rule stays the same.
2. **The call counter to a shared one,** because the 30 calls count per key, not per server.
3. **The web chat to WhatsApp.** Only the Channels box changes.
4. **Logins and roles for the desk,** with a record of who opened which chat.
5. **A higher call limit from the TMS team.** At 30 calls a minute, reading 2,000 open cases takes about 4 minutes.
6. **Real delivery results.** In the sandbox, "rescued" means the customer agreed and the TMS accepted the slot. Only the courier's next run shows if the parcel was really delivered.
