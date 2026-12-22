# Check against the brief

Every line of the brief, and the mechanic that handles it. The number is the step that builds it.

## Must have

| What it asks for | Where it is handled |
|---|---|
| Discovery page, 2 pages at most | `docs/discovery.md` (a document) |
| Retry when the TMS fails | TMS client: Try again, slower each time (2)<br>TMS client: Clear errors (2) |
| Stay under 30 calls a minute | TMS client: 30 calls a minute (2) |
| Read every page of the list | TMS client: Read every page (2) |
| No double reschedules | Write-back: One ticket per decision (1)<br>Write-back: Save before sending (2)<br>Channels: One message at a time (4) |
| The right conversation for each failure reason | Conversation: Opening message (4)<br>Decide: What's allowed (4) |
| Replies in the customer's language | Understand: Spot the language (3)<br>Decide: Approved replies (4) |
| Get a clear result out of free text | Understand: Ask the AI (3)<br>Understand: Check the AI's answer (3)<br>Conversation: Chat stages (1) |
| A new delivery slot | Decide: Dates and slots (1)<br>Conversation: Suggest an answer (1) |
| A corrected address with landmark, and a pincode check | Understand: Read the address ourselves (3)<br>Decide: Pincode check first (4) |
| Switch from cash to prepaid | Decide: A fix still needs a slot (4)<br>Decide: What's allowed (4) |
| Confirm it back to the customer | Conversation: Read back, then write (4) |
| One reminder if there is no reply | Conversation: One reminder (4) |
| Close politely on refusal or abuse | Conversation: Stay on track, or close politely (4)<br>Decide: Returns (4) |
| Write the re-attempt, address or return to the TMS | Write-back: Right order (2)<br>Write-back: Compare the answer (2)<br>Write-back: Give up safely (2) |
| A timeline of every event for each shipment | Timeline: Every step, in order (1)<br>Ops console: Chat and timeline (5) |
| Live list with filters | Ops console: Live list (5) |
| See the conversation | Ops console: Chat and timeline (5) |
| A person can take over | Conversation: Hand over to a person (4)<br>Ops console: Chat and timeline (5) |
| Contacted, resolved, rescued % and time to resolve | Timeline: The desk's numbers (5) |
| Personal data hidden from the AI and from logs | Understand: Hide personal data (3)<br>Timeline: Mask before saving (3)<br>Proof: Leak test (3) |
| Never promise refunds or discounts | Decide: Never promise money (4)<br>Decide: Approved replies (4) |
| STOP opts the customer out | Understand: STOP check (3)<br>Understand: Ask the AI (3)<br>Timeline: STOP list (3)<br>Write-back: Right order (2) |

## Good to have

| What it asks for | Where it is handled |
|---|---|
| Accuracy on the 300 sample chats | Proof: Score the chats (3) |
| Rupees per rescued shipment | Understand: Count the cost (3)<br>Timeline: The desk's numbers (5) |
| Settings per brand: tone, allowed actions, languages | Foundation: Brand settings (4) |

## Bonus

| What it asks for | Where it is handled |
|---|---|
| Voice call for customers who don't reply | Channels: Voice call (5) |
| Check that a pincode is served | Decide: Pincode check first (4) |
| Replies in Hindi or Tamil script | Decide: Approved replies (4)<br>Understand: Spot the language (3) |

## How it gets tested

| What it asks for | Where it is handled |
|---|---|
| Two endpoints in an exact format, switched on by a setting | Channels: Judges' test door (1)<br>Foundation: Keys and switches (1) |
| Read the shipment with the key that comes with the test | TMS client: Right key (1)<br>Intake: Open a case (1) |
| Reply only when the TMS write is finished | Channels: One message at a time (4)<br>Write-back: Give up safely (2) |
| The TMS sometimes loses its answer to a write that worked | Write-back: One ticket per decision (1)<br>Write-back: Compare the answer (2)<br>Proof: Fake TMS (2) |
| Hidden conversations with unusual customers | Conversation: Two requests in one message (4)<br>Conversation: Change of mind (4)<br>Proof: Score the chats (3) |

## What the client said on the call

| What it asks for | Where it is handled |
|---|---|
| Reach every customer within 30 minutes | Intake: Start within 30 minutes (2)<br>Intake: Look on a timer (2) |
| Keep polling, because the webhook drops events | Intake: Look on a timer (2)<br>Intake: Skip what we know (2) |
| Today to 3 days ahead, and no Sundays | Decide: Dates and slots (1)<br>Foundation: India clock (1) |
| 'I never ordered this': don't argue, and if they insist, mark it as a return | Decide: Returns (4) |
| No reply after one reminder: it goes to the desk | Conversation: One reminder (4)<br>Conversation: Hand over to a person (4) |

## Traps we found by testing the TMS

| What it asks for | Where it is handled |
|---|---|
| Same ticket with a new slot: it says OK but keeps the old slot | Write-back: Compare the answer (2)<br>Conversation: Change of mind (4) |
| It accepts a slot that has already passed | Decide: Dates and slots (1)<br>Foundation: India clock (1) |
| It accepts an address without a landmark | Understand: Read the address ourselves (3) |
| An address fix or prepaid switch leaves no delivery date | Decide: A fix still needs a slot (4) |
| It accepts a booking after a return | Decide: Returns (4) |
| It refuses a booking after an opt-out | Write-back: Right order (2) |
| All fresh test shipments share one phone number | Timeline: STOP list (3) |

## Engineering

| What it asks for | Where it is handled |
|---|---|
| A live link that stays up until 31 January | Foundation: Live server (1)<br>Timeline: One database file (1) |
| A WhatsApp-style chat | Channels: Web chat page (1) |
| Automatic tests | Proof: Full journeys (1)<br>Proof: Checks on every commit (2) |
| README.md and ARCHITECTURE.md | `README.md` and `ARCHITECTURE.md` (a document) |

## Our own additions

| What it asks for | Where it is handled |
|---|---|
| Try any language in seconds | Ops console: New test shipment (5) |
| See which boxes a real case went through | Ops console: Light up the path (5) |
| Boxes that fit together | Foundation: Handover shapes (1) |
