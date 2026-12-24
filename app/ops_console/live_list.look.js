"use strict";
// Shared by all our pages: words, small parts and the two pictures (steps and bars).
const $ = id => document.getElementById(id);
const LANGUAGES = { en: "English", hinglish: "Hinglish", hi: "Hindi", ta: "Tamil" };
const REASONS = { ADDRESS_ISSUE: "Wrong address", CUSTOMER_NOT_REACHABLE: "Not reachable", CUSTOMER_REFUSED: "Refused it",
                  FUTURE_DELIVERY_REQUESTED: "Asked for later", COD_NOT_READY: "Cash not ready" };
const QUEUES = { stuck: "Needs you", taken: "With a person", waiting: "Waiting for a reply", silent: "No reply", booked: "Booked",
                 returned: "Going back", stopped: "Said STOP", closed: "Closed politely", new: "Not started yet" };
const BOXES = { intake: "Intake", channels: "Channels", conversation: "Conversation", understand: "Understand", decide: "Decide",
                write_back: "Write-back", tms_client: "TMS client", timeline: "Timeline", ops_console: "Ops console" };

// Icons: Lucide, ISC licence
const ICONS = {
  box: '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><path d="M3.29 7 12 12l8.71-5"/>',
  chat: '<path d="M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>', person: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  code: '<path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/>', check: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>', back: '<path d="m15 18-6-6 6-6"/>',
  bars: '<path d="M5 21v-6"/><path d="M12 21V3"/><path d="M19 21V9"/>', rupee: '<path d="M6 3h12"/><path d="M6 8h12"/><path d="m6 13 8.5 8"/><path d="M6 13h3"/><path d="M9 13c6.667 0 6.667-10 0-10"/>',
  sliders: '<path d="M10 5H3"/><path d="M12 19H3"/><path d="M14 3v4"/><path d="M16 17v4"/><path d="M21 12h-9"/><path d="M21 19h-5"/><path d="M21 5h-7"/><path d="M8 10v4"/><path d="M8 12H3"/>',
  path: '<path d="M9 5h8.5a1 1 0 0 1 0 7h-11a1 1 0 0 0 0 7H15"/><circle cx="18" cy="19" r="3"/><circle cx="6" cy="5" r="3"/>',
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = ICONS[name];                  // our own drawing, never text from outside
  return svg;
}
for (const place of document.querySelectorAll("[data-icon]")) place.prepend(icon(place.dataset.icon));

function add(parent, tag, text, look) {         // text only, so nothing from outside can run as code
  const item = parent.appendChild(document.createElement(tag));
  item.textContent = text ?? "";
  if (look) item.className = look;
  return item;
}

function ago(at) {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(at)) / 60000));
  return minutes < 60 ? minutes + " min" : minutes < 2880 ? Math.round(minutes / 60) + " h" : Math.round(minutes / 1440) + " days";
}

const number = n => n.toLocaleString("en-IN");
const dayName = (day, long) => new Date(day + "T00:00").toLocaleDateString("en-GB", { weekday: long ? "short" : undefined, day: "numeric", month: "short" }).replace(",", "");

/** The tile of a brand. A brand always has the same colour. */
function face(tile, brand, look = "") {
  let sum = 0;
  for (const letter of brand) sum = (sum * 57 + letter.charCodeAt(0)) % 997;   // spreads our ten brands over the six colours
  tile.className = `face ${look} c${sum % 6}`;
  tile.textContent = brand.replace(/^the /i, "")[0].toUpperCase();
  tile.setAttribute("aria-hidden", "true");
}

function showTags(place, c) {
  place.replaceChildren();
  add(place, "span", REASONS[c.reason] || c.reason, "tag reason");
  add(place, "span", LANGUAGES[c.language] || c.language, "tag").prepend(icon("globe"));
}

function showStatus(place, queue, words) {
  place.replaceChildren();
  add(place, "span", "", "dot " + queue);
  add(place, "span", words);
}

/* The agent's steps are saved in short code words. Here they become sentences. A word we don't know is shown as it is. */
const SAID = { yes: "said yes", no: "said no", still_wants: "still wants the parcel", new_slot: "wants another time", new_address: "gave an address", prepaid: "wants to pay online",
  return: "wants to send it back", never_ordered: "never ordered it", stop: "said STOP", discount: "asked for a discount or a refund", abuse: "is angry", what_parcel: "asked which parcel it is",
  off_topic: "wrote about something else", unclear: "wrote something unclear", what_time: "asked what time", complaint: "complained", thanks: "said thanks", not_sure: "is not sure yet",
  far_day: "wants a day too far ahead", keep_cash: "wants to pay cash", address_ok: "says the address is right", how_to_pay: "asked how to pay", special_wish: "has a special wish",
  our_rules: "asked about our rules", change_later: "asked if the time can change later", ask_brand: "asked something only the brand knows",
  person: "wants to talk to a person", night: "wants us to come at night" };
const ASKED = { slot: "for a delivery time", address: "what is wrong with the address", pay_online: "if they want to pay online", want_it: "if they still want it", return: "if it should go back",
  house: "for the house number", landmark: "for a landmark", pincode: "for the pincode", right_address: "for the right address", confirm_address: "if the new address is right",
  pincode_or_return: "for another pincode, or a return" };
const all = (words, names) => words.split(", ").map(word => names[word] || word).join(" and ");
const dates = text => text.replace(/\d{4}-\d\d-\d\d/g, day => dayName(day, true));

function plain(what) {
  const [, start, rest] = /^(read as|asked the|offered|sending|done:) (.+?)(?: question)?$/.exec(what) || [];
  const words = start === "read as" ? "Customer " + all(rest, SAID) : start === "asked the" ? "Asked " + (ASKED[rest] || rest)
    : start === "sending" ? "Sending to the TMS: " + dates(rest) : start === "done:" ? "Saved in the TMS: " + dates(rest)
    : what === "case opened" ? "Failed delivery received" : what === "slot allowed" ? "Our rules allow this time" : what === "slot refused" ? "Our rules don't allow this time" : dates(what);
  return words[0].toUpperCase() + words.slice(1);
}

function plainWhy(why) {
  const said = /^they said: (.+)$/.exec(why);
  if (!said) return REASONS[why] || why;
  return said[1] === "no request" ? "the customer asked for no change" : "the customer " + all(said[1], SAID);
}

function showSteps(place, steps) {
  const atEnd = place.scrollHeight - place.scrollTop - place.clientHeight < 40;
  place.replaceChildren();
  for (const s of steps) {
    const item = add(place, "li"), stuck = /person has to|person to look|person takes over|passed to the desk|is not done|refused/.test(s.what);
    add(item, "span", "", "dot " + (stuck ? "stuck" : /^done:|is done$/.test(s.what) ? "booked" : s.what.startsWith("sending") ? "sent" : "plain"));
    const words = add(item, "div");
    add(words, "b", plain(s.what));
    add(words, "small", `${BOXES[s.box] || s.box}: ${plainWhy(s.why)}`);
    add(item, "time", s.at.slice(11, 16));
  }
  if (atEnd) place.scrollTop = place.scrollHeight;
}

/** booked: { "2026-12-25": { morning: 18, evening: 34 } }. Shows the newest three days. */
function showBars(place, booked) {
  const days = Object.keys(booked).sort().slice(-3), slots = ["morning", "afternoon", "evening"];
  const all = days.flatMap(day => slots.map(slot => ({ day, slot, count: booked[day][slot] || 0 })));
  const most = Math.max(0, ...all.map(bar => bar.count)), step = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find(size => size * 3 > most) || 2000;
  const focused = [...place.querySelectorAll(".bar")].indexOf(document.activeElement);
  place.replaceChildren();
  if (!days.length) return add(place, "p", "Nothing is booked yet.", "quiet");
  const bars = add(place, "div", "", "bars"), top = most * 1.25;
  for (let line = step; line < top; line += step) {
    const rule = add(bars, "i");
    rule.style.bottom = 100 * line / top + "%";
    add(rule, "span", number(line));
  }
  all.forEach(({ day, slot, count }, i) => {
    const bar = add(bars, "div", "", "bar" + (count === most && all.findIndex(b => b.count === most) === i ? " most" : "") + (i === 0 ? " first" : i === all.length - 1 ? " last" : ""));
    bar.tabIndex = 0;
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", `${dayName(day)}, ${slot}: ${count} booked`);
    bar.dataset.count = count;
    bar.style.setProperty("--h", 100 * count / top + "%");
    const tip = add(bar, "span");
    add(tip, "b", number(count));
    tip.append(`${dayName(day)}, ${slot}`);
    if (i === focused) bar.focus();
  });
  const axis = add(place, "div", "", "axis");
  for (const day of days) add(axis, "span", dayName(day));
  add(place, "p", "Morning, afternoon and evening of each day", "foot");
}
const bookedIn = booked => Object.values(booked).flatMap(day => Object.values(day)).reduce((sum, count) => sum + count, 0);
