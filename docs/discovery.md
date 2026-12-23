# Discovery

## The problem

When a courier can't deliver a cash-on-delivery parcel, the courier reports a failed delivery (an NDR). If nobody fixes the problem quickly, the parcel goes back to the seller. This is called RTO, and today it happens to **31%** of parcels.

Most of these failures can be fixed with one short conversation. I counted the reasons in the 2,000 failed deliveries in the data pack:

| Reason | Cases | Can a chat fix it? |
|---|---|---|
| Customer not reachable | 757 | Yes, agree on a new slot |
| Problem with the address | 462 | Yes, get the right address and landmark |
| Customer refused | 266 | Sometimes. Many of them say they never ordered it |
| Customer wants it later | 270 | Yes, agree on a new slot |
| Cash not ready | 245 | Yes, switch to prepaid or pick another day |

So **87%** of the failures have a reason that a chat could fix.

## Who is involved

- **The customer** wants the parcel at a time that suits them, and wants to be asked in their own language.
- **The NDR desk** is 40 people in Gurugram, led by Fatima. They need to spend their time on the difficult cases, not the simple ones.
- **Ritu, the head of operations,** needs fewer returns, at a cost below ₹10 for each rescued parcel.
- **The brands** lose the sale when a parcel comes back. Each has its own tone and its own rules.
- **Legal** needs phone numbers and addresses kept away from the AI, and every STOP respected.

## What happens today

1. The courier can't deliver, and the failure is saved in the TMS, Dellivery's delivery system.
2. The desk calls customers one by one from a spreadsheet.
3. They reach only about **35%** of customers, usually after the parcel is already marked for return.

The two biggest problems are that the call comes too late, and that most customers are never reached.

## What I am building

A chat agent that writes to the customer within 30 minutes, agrees on a fix, and saves it in the TMS. The desk can see every chat and take over at any time.

The main decision is that **the AI only understands the message, and my code makes every decision.** The AI can turn "kal shaam ko aana" into "tomorrow evening". It can't book anything, and it can't promise a refund.

## How I will know it works

"Rescued" means that the customer agreed to a fix and it was saved in the TMS.

| What I measure | Today | Goal |
|---|---|---|
| Parcels that go back to the seller | 31% | Under 24% |
| Customers reached | About 35% | Contact everyone within 30 minutes |
| Re-attempts that end in a delivery | Not known | Above 70% |
| Time to resolve a case (median) | Not known | Under 2 hours |
| Cost for each rescued parcel | Not known | Under ₹10 |
| Double bookings | Not known | Zero |

The test system can't show real deliveries. In a real rollout, I would compare brands that use the agent with brands that stay with the phone desk.

## Scope

**In:**
- All five failure reasons, in English, Hinglish, Hindi and Tamil
- A new slot, a corrected address, a switch to prepaid, or a return
- One reminder, STOP, and handing over to a person
- A screen for the desk, with every step saved for each parcel

**Out, on purpose:**
- **Real WhatsApp messages.** Business approval takes time, so I use a web chat that looks like it.
- **Refunds and discounts.** The agent never promises money.
- **Our own AI model.** It needs a costly server that must always stay on.
- **Staff logins and roles.** A real rollout needs them, but they don't show if the idea works.

## Risks

| What could go wrong | What I do about it |
|---|---|
| The TMS saves a booking but its answer gets lost, so we book twice | One ticket number for each decision, saved before sending. In my test, 200 bookings on a TMS that loses answers gave exactly 200 |
| The TMS says OK but keeps the old slot | Compare its answer with what we asked for |
| The AI misreads a customer | Repeat the decision and wait for a yes. If the AI isn't sure, ask again or pass it to a person |
| Private data reaches the AI | Remove phone numbers, names and addresses first. An automatic test checks this |
| A customer says STOP and still gets a message | Check the STOP list before every message |
| The TMS alert for a new failure is lost | Read the full list every few minutes |
| The TMS is slow or down | Try again, slower each time. Then tell the customer the truth and pass the case to the desk |

## What I would check in the first week

- How many customers we reached within 30 minutes
- How many confirmed slots ended in a real delivery
- 50 chats a day, read by a person, to find wrong decisions
- How many customers said STOP
- The cost for each rescued parcel
