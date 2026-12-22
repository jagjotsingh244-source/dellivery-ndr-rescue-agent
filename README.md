# Dellivery NDR Rescue

When a courier can't deliver a cash-on-delivery parcel, the parcel often goes back to the seller and everyone loses money. An "NDR" is the courier's report of that failed delivery.

This project is a chat agent that contacts the customer soon after a failed delivery, fixes the problem in their own language, and writes the result back to Dellivery's delivery system (the TMS).

**Status:** being built, one step at a time. Each commit is one finished step.

## How it fits together

```mermaid
flowchart LR
  customer([Customer]) -->|chats| channels
  judges([Judges' test script]) -->|plays customers| channels
  desk([Dellivery desk]) -->|watches, steps in| console

  subgraph agent [Our agent]
    channels[Channels] -->|message in, reply out| conversation
    intake[Intake] -->|new case| conversation[Conversation]
    conversation -->|what did they say?| understand[Understand]
    conversation -->|what should we do?| decide[Decide]
    conversation -->|do this, once| writeback[Write-back]
    conversation -->|every step| timeline[(Timeline)]
    console[Ops console] -->|take over, hand back| conversation
    console -->|show me the chats| timeline
    decide -->|is this pincode served?| client[TMS client]
    writeback -->|save the ticket first| timeline
    writeback -->|booking + ticket number| client
    intake -->|any new failed deliveries?| client
  end

  understand -->|personal data hidden| ai([AI model])
  client --> tms([TMS])
```

**Conversation** is the manager. It asks **Understand** what the customer said, asks **Decide** what the rules allow, and tells **Write-back** to do it once. The AI only reads messages. Our own code makes every decision.

The full map, with everything inside each box, is in [docs/map](docs/map/README.md). It has 60 mechanics, and each one is [checked against the brief](docs/map/brief-check.md).
