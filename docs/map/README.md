# The map

This is the map of the whole project. Start with the big picture, then open a box to see every mechanic inside it.

## Open it

**[Open the clickable map online](https://jagjotsingh244-source.github.io/dellivery-ndr-rescue-agent/floorplan/).** There is nothing to install. It is drawn from the code and follows one parcel through it, from left to right.

The rest of this page is about the design map in this folder. It shows the 11 boxes, and the reasons for every part are in [`boxes/`](boxes/). To open it on your own computer, you need [Node](https://nodejs.org) 22.24 or newer. From the project folder, run:

```bash
npx likec4@1.62.0 start docs/map
```

## Move around

- **Open a box:** point at it, then click the small magnifier at its bottom.
- **Read the details:** click the small card in the top corner of a box or a mechanic.
- **See every picture:** click the title at the top left.

## What's on it

| Picture | What it shows |
|---|---|
| 1. The whole journey | The boxes, and what each one hands to the next |
| 2. Inside each box | Every mechanic in that box, in the order it happens |
| 3. Rules that cross boxes | Mechanics in different boxes that must fit together, such as STOP |
| 4. Stories, step by step | One shipment from start to finish |
| 5. What each step builds | Which mechanics belong to which step |

## How a mechanic gets built

No code is written for a mechanic until these four questions are answered in its box's file:

1. What does it do?
2. Why this way?
3. How can it fail?
4. What does it need from other boxes, and what does it give them?

The colour shows how far it is: **grey** is not explained yet, **amber** is explained, and **green** is built and tested.

A dotted line joins two mechanics in different boxes that must fit together. Once both are built, they get tested as a pair.

## The steps

| Step | It's done when | Mechanics |
|---|---|---|
| 1. One yes, live | One customer says yes on the live link, and the booking reaches the TMS | 15 |
| 2. Never book twice | 200 bookings go through a TMS that loses answers, and exactly 200 are booked | 13 |
| 3. Understand anyone | Messages are read correctly in four languages, STOP works, and no personal data leaks | 11 |
| 4. The whole conversation | All 300 sample chats end with the right result | 15 |
| 5. The desk's screen and voice | A stuck chat can be found, taken over, answered and given back on the live link | 6 |
| 6. Freeze and rehearse | Everything passes on the live link, and the documents are finished | 0 |

Every box is connected from step 1, even where part of it is still a simple stand-in. For example, Understand starts out knowing only the word "yes", and the Ops console starts as a plain list.

Every line of the brief has a mechanic that handles it. See [the check against the brief](brief-check.md).

## The files

| File | What it holds |
|---|---|
| `boxes.c4` | The boxes and what each one is for |
| `boxes/` | One file per box, with its mechanics |
| `handovers.c4` | What one box hands to another |
| `links.c4` | Mechanics in different boxes that must fit together |
| `views.c4` | The pictures |
| `look.c4` | Shapes and colours |
