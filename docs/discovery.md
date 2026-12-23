# Discovery

## The problem

About **18%** of Dellivery's cash-on-delivery orders fail on the first attempt. Each failure is reported as an NDR. If nobody fixes it, the parcel goes back to the seller. This is called RTO. Each return costs the brand **₹150 to ₹200** in two-way freight, and brands are leaving Dellivery because of it.

I counted the reasons in the 2,000 failed deliveries we were given:

| Reason | Cases | Can a chat fix it? |
|---|---|---|
| Customer not reachable | 757 | Yes, agree on a new slot |
| Problem with the address | 462 | Yes, get the house number, landmark and pincode |
| Customer wants it later | 270 | Yes, agree on a new slot |
| Cash not ready | 245 | Yes, switch to prepaid |
| Customer refused | 266 | Sometimes. In 130 of these, the customer says they never ordered it |

Leaving out the refused ones, **87%** have a reason that a chat could fix.

## Users

- **Customers** want the parcel at a time that suits them. They write in English, Hinglish, Hindi or Tamil, and some are angry.
- **The NDR desk**, 40 people in Gurugram led by Fatima, wants to see every chat and step into any of them.
- **Ritu, Head of Last-Mile Operations,** wants fewer returns, and wants to know how many parcels were rescued and what each rescue costs.
- **Brands** don't want anyone to promise refunds, discounts or free delivery in their name.
- **Couriers** get penalised if the same delivery is booked twice.

## Today's process

1. A delivery fails, and the TMS (Dellivery's transport system) records it.
2. The desk calls customers from a spreadsheet.
3. They reach about **35%** of them, usually after the courier has already marked the parcel for return.

So the call comes too late, and most customers are never reached.

## What I am building

A chat agent that contacts the customer within 30 minutes of the failed attempt, agrees on a fix, and writes it to the TMS. The desk can take over any chat.

My main decision: **the AI only understands the message, and code makes every decision.** The AI can turn "kal shaam ko aana" into "tomorrow evening". It can't book anything or promise a refund.

## Success metrics

"Rescued" means the customer agreed to a new delivery and it was written to the TMS.

| Metric | Today | Goal |
|---|---|---|
| RTO rate on the pilot brands, in 4 weeks | 31% | Below 24% |
| Re-attempts that succeed | Not given | Above 70% |
| Time to resolve (median) | Not given | Under 2 hours |
| Customers contacted within 30 minutes | Not given | All of them |
| Cost per rescued parcel | Not given | Not more than ₹10 |
| Double bookings | It happened last quarter | Zero |

The sandbox can't show real deliveries, so there I can only measure rescues, time and cost. RTO and re-attempt success need the real pilot.

## Scope

**In:** all five reasons, four languages, a new slot, a corrected address, a switch to prepaid, a return, one reminder, STOP, handing over to the desk, and a screen with every chat and every step.

**Out, on purpose:**
- **Real WhatsApp.** Business approval takes time, so I use a web chat that looks like it.
- **Refunds, discounts and free delivery.** Brands don't allow these promises.
- **Our own AI model.** It needs a costly server that is always on.
- **Staff logins and roles.** A real rollout needs them, but they don't show whether the idea works.

## Risks

| Risk | How I handle it |
|---|---|
| The TMS saves a booking but its answer gets lost, so a retry books twice | One ticket number per decision, saved before sending. 200 test bookings on a TMS that loses answers gave exactly 200 |
| The TMS is slow, fails, or allows only 30 calls a minute | Try again, slower each time, with live chats first. If it still fails, tell the customer the truth and pass it to the desk |
| The TMS alert for a new failure gets dropped | Read the full list every few minutes |
| The AI misunderstands a customer | Repeat the decision and wait for a yes. If it's still not clear, pass it to a person |
| A phone number or address reaches the AI or a log, which Legal doesn't allow | Remove them first, and test for it automatically |
| Someone says STOP and gets another message | Opt them out in the TMS, and check our STOP list before every message |
| The new pincode is wrong or not served | Check it with the TMS before saving the address |

## What I would measure in week 1

- Customers contacted within 30 minutes
- Confirmed slots that ended in a real delivery
- Wrong decisions, found by reading 50 chats a day
- How many customers said STOP
- Cost per rescued parcel, compared with the phone desk
