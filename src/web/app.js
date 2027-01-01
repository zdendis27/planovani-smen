"use strict";

const WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const TIME_FIELDS = ["shift", "weekdays", "from", "to", "except"];

// Fields of every rule type, the same as in config.py.
const RULES = {
  ban: { label: "Doctor cannot work", fields: ["who", ...TIME_FIELDS] },
  count: { label: "Number of shifts", fields: ["who", "min", "max", "period", "shift"] },
  qualification: { label: "Required qualification", fields: ["qualification", "min", ...TIME_FIELDS] },
  pair: { label: "Working together", fields: ["who", "relation", "with", ...TIME_FIELDS] },
  sequence: { label: "Shift on the next day", fields: ["who", "after", "forbidden"] },
  days_in_row: { label: "Days in a row", fields: ["who", "max"] },
};
const FOR_EVERYONE = ["count", "sequence", "days_in_row"];
const NEW_RULES = {
  ban: {},
  count: { max: 1, period: "day" },
  qualification: { qualification: "", min: 1 },
  pair: { relation: "never", with: [] },
  sequence: { after: "night", forbidden: "day" },
  days_in_row: { max: 3 },
};

const LABELS = {
  who: "Who", shift: "Shift", weekdays: "Only on", from: "From", to: "To",
  except: "Except dates (YYYY-MM-DD, ...)", min: "At least", max: "At most", period: "Per",
  qualification: "Qualification", relation: "Relation", with: "With",
  after: "After", forbidden: "Cannot work",
};
const CHOICES = {
  shift: { "": "any", day: "day", night: "night" },
  period: { day: "day", week: "week", total: "whole period" },
  relation: { never: "never with", only: "only with one of" },
  after: { day: "day", night: "night" },
  forbidden: { day: "day", night: "night" },
};
const EXPLANATIONS = {
  ready: "Nothing is being computed.",
  running: "The search is in progress.",
  paused: "Press Resume to continue.",
  complete: "All possibilities were searched, the number is final.",
  "limit reached": "The requested number was found, there may be more schedules.",
  timeout: "The time is over, there may be more schedules.",
  "stopped by user": "The search was not finished, there may be more schedules.",
  error: "The search failed, the result is not complete.",
};

// The situation being edited. Doctors are a list here, so they can be renamed easily.
let doctors = [];
let rules = [];
let wishes = [];

let shownRun = "";      // run whose schedule is in the table
let lastState = "";
let index = 0;          // order of the schedule in the table
let shownSlots = [];    // slots in the table, a replacement changes them only here
let statusTimer = null;

const byId = (id) => document.getElementById(id);

/** Creates an HTML element. Texts are never inserted as HTML, so names cannot break the page. */
function create(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}

// ---------- Communication with the server ----------

/** Sends a request and returns the decoded answer. Throws Error with the text from the server. */
async function request(path, data) {
  const options = data === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  };
  const response = await fetch(path, options);
  const answer = await response.json();
  if (!response.ok) throw new Error(answer.error);
  return answer;
}

/** Runs a function after a click and shows its error, if there is any. */
function onClick(id, action) {
  byId(id).addEventListener("click", () => runAction(action));
}

async function runAction(action) {
  showMessage("");
  try {
    await action();
  } catch (error) {
    showMessage(error.message);
  }
}

function showMessage(text) {
  byId("message").textContent = text;
  byId("message").hidden = text === "";
}

// ---------- Form ----------

/** Creates an input for one field of a rule or a wish. An empty value removes the field. */
function createField(rule, field) {
  const save = (value) => {
    if (value === "" || value.length === 0) delete rule[field];
    else rule[field] = value;
  };
  if (field === "weekdays") return createCheckboxes(rule, field, WEEKDAYS);
  if (field === "with") return createCheckboxes(rule, field, doctors.map((d) => d.name));

  let input;
  if (field === "who" || field in CHOICES) {
    const options = field === "who" ? doctorOptions(rule) : CHOICES[field];
    input = create("select", {}, ...Object.entries(options).map(
      ([value, text]) => create("option", { value }, text)));
    input.value = rule[field] ?? "";
    input.onchange = () => save(input.value);
  } else if (field === "min" || field === "max") {
    input = create("input", { type: "number", min: 0, value: rule[field] ?? "" });
    input.onchange = () => save(input.value === "" ? "" : Number(input.value));
  } else if (field === "except") {
    input = create("input", { value: (rule[field] ?? []).join(", ") });
    input.onchange = () => save(splitList(input.value));
  } else {
    const type = field === "qualification" ? "text" : "date";
    input = create("input", { type, value: rule[field] ?? "" });
    input.onchange = () => save(input.value.trim());
  }
  return create("label", {}, LABELS[field], input);
}

function doctorOptions(rule) {
  const options = {};
  if (FOR_EVERYONE.includes(rule.type)) options.everyone = "everyone";
  for (const doctor of doctors) options[doctor.name] = doctor.name;
  // A removed doctor stays visible, so that the user notices the rule must be changed.
  if (rule.who && !(rule.who in options)) options[rule.who] = `${rule.who} (removed)`;
  return options;
}

function createCheckboxes(rule, field, values) {
  // A removed doctor stays visible here too.
  const all = [...new Set([...values, ...(rule[field] ?? [])])];
  const boxes = all.map((value) => create("input", {
    type: "checkbox", value, checked: (rule[field] ?? []).includes(value),
  }));
  for (const box of boxes) {
    box.onchange = () => {
      const checked = boxes.filter((b) => b.checked).map((b) => b.value);
      // "with" is a required field, so an empty list stays there.
      if (checked.length === 0 && field === "weekdays") delete rule[field];
      else rule[field] = checked;
    };
  }
  return create("fieldset", {}, create("legend", {}, LABELS[field]),
    ...boxes.map((box) => create("label", {}, box, ` ${box.value}`)));
}

function splitList(text) {
  return text.split(",").map((part) => part.trim()).filter((part) => part !== "");
}

/** Draws the lists of doctors, rules and wishes again. */
function drawLists() {
  byId("doctors").replaceChildren(...doctors.map((doctor) => {
    const name = create("input", { value: doctor.name });
    name.onchange = () => renameDoctor(doctor, name.value.trim());
    const skills = create("input", { value: doctor.qualifications.join(", ") });
    skills.onchange = () => { doctor.qualifications = splitList(skills.value); };
    return create("div", { className: "item" }, create("label", {}, "Name", name),
      create("label", { className: "wide" }, "Qualifications (separated by commas)", skills),
      createRemoveButton(doctors, doctor));
  }));
  byId("rules").replaceChildren(...rules.map((rule) => create("div", { className: "item" },
    create("strong", {}, RULES[rule.type]?.label ?? rule.type),
    ...(RULES[rule.type]?.fields ?? []).map((field) => createField(rule, field)),
    createRemoveButton(rules, rule))));
  byId("wishes").replaceChildren(...wishes.map((wish) => create("div", { className: "item" },
    ...["who", ...TIME_FIELDS].map((field) => createField(wish, field)),
    createRemoveButton(wishes, wish))));
}

function createRemoveButton(list, item) {
  const button = create("button", { className: "remove" }, "Remove");
  button.onclick = () => {
    list.splice(list.indexOf(item), 1);
    drawLists();
  };
  return button;
}

/** Changes the name of a doctor, also in all rules and wishes. */
function renameDoctor(doctor, newName) {
  if (newName === "" || doctors.some((d) => d !== doctor && d.name === newName)) {
    showMessage("Every doctor must have a different name.");
  } else {
    showMessage("");
    for (const item of [...rules, ...wishes]) {
      if (item.who === doctor.name) item.who = newName;
      if (item.with) item.with = item.with.map((n) => (n === doctor.name ? newName : n));
    }
    doctor.name = newName;
  }
  drawLists();
}

/** Puts a loaded situation into the form. */
function fillForm(situation) {
  byId("title").value = situation.title ?? "";
  byId("start-date").value = situation.start;
  byId("day-count").value = situation.day_count;
  for (const type of ["weekday", "weekend"]) {
    for (const shift of ["day", "night"]) {
      byId(`${type}-${shift}`).value = situation.staffing[type][shift];
    }
  }
  doctors = Object.entries(situation.doctors).map(
    ([name, qualifications]) => ({ name, qualifications }));
  rules = situation.rules;
  wishes = situation.wishes ?? [];
  drawLists();
}

/** Creates a situation in the same format as the JSON files. */
function readForm() {
  const number = (id) => byId(id).valueAsNumber;      // an empty input is sent as null
  return {
    title: byId("title").value,
    doctors: Object.fromEntries(doctors.map((d) => [d.name, d.qualifications])),
    start: byId("start-date").value,
    day_count: number("day-count"),
    staffing: {
      weekday: { day: number("weekday-day"), night: number("weekday-night") },
      weekend: { day: number("weekend-day"), night: number("weekend-night") },
    },
    rules,
    wishes,
  };
}

function readSettings() {
  const mode = byId("mode").value;
  const value = byId("value").valueAsNumber;
  if (mode !== "all" && !(value > 0)) throw new Error("Enter a number greater than 0.");
  return {
    situation: readForm(),
    processes: byId("processes").valueAsNumber,
    limit: mode === "limit" ? value : null,
    timeout: mode === "timeout" ? value : null,
  };
}

async function loadSavedNames(selected) {
  const names = await request("/situations");
  byId("saved").replaceChildren(...names.map((name) => create("option", {}, name)));
  if (selected) byId("saved").value = selected;
}

async function loadSituation() {
  const name = byId("saved").value;
  if (name === "") return;
  fillForm(await request(`/situation?name=${encodeURIComponent(name)}`));
  byId("file-name").value = name;
}

// ---------- State of the search ----------

/** Asks for the state and plans the next question. */
async function updateStatus() {
  clearTimeout(statusTimer);
  try {
    const status = await request("/status");
    showStatus(status);
    // A new run, or the end of a run, which can change the order of the schedules.
    if (status.run !== shownRun || status.state !== lastState) {
      if (status.run !== shownRun) index = 0;
      shownRun = status.run;
      lastState = status.state;
      await showSchedule();
    } else if (status.saved > 0) {
      showCount(status.saved);
      if (byId("pager").hidden) await showSchedule();
    }
  } catch (error) {
    showMessage("The application does not respond. Start it again.");
  }
  clearTimeout(statusTimer);    // a click could have planned another one meanwhile
  statusTimer = setTimeout(updateStatus, 1000);
}

function showStatus(status) {
  const active = status.state === "running" || status.state === "paused";
  byId("start").disabled = active;
  byId("pause").disabled = status.state !== "running";
  byId("resume").disabled = status.state !== "paused";
  byId("restart").disabled = status.state === "ready";

  byId("state").textContent = status.state[0].toUpperCase() + status.state.slice(1);
  let explanation = EXPLANATIONS[status.state];
  if (status.state === "complete" && status.found === 0) {
    explanation = "No schedule meets all the rules.";
    if (status.impossible_day) explanation += ` ${status.impossible_day} cannot be filled.`;
  }
  if (status.error) explanation += ` ${status.error}`;
  byId("explanation").textContent = explanation;
  byId("log-error").hidden = !status.log_error;
  const logError = `The log cannot be written, the search is not affected. ${status.log_error}`;
  // The text is changed only once, so a screen reader does not repeat it every second.
  if (status.log_error && byId("log-error").textContent !== logError) {
    byId("log-error").textContent = logError;
  }
  if (status.state === "ready") return;

  byId("numbers").textContent = `Schedules found: ${status.found.toLocaleString("en")}` +
    ` | Time: ${status.elapsed.toFixed(1)} s` +
    ` | Tasks: ${status.tasks_done} of ${status.tasks_total}`;
  byId("progress").value = status.tasks_done;
  byId("progress").max = status.tasks_total || 1;
  byId("processes-list").replaceChildren(...Object.entries(status.activity).map(
    ([number, activity]) => create("li", {}, `Process ${number}: ` +
      (status.state === "paused" ? `paused, ${activity}` : activity))));
}

// ---------- Table with a schedule ----------

async function showSchedule() {
  const schedule = await request(`/schedule?index=${index}`);
  byId("pager").hidden = schedule.count === 0;
  byId("lucky-hint").hidden = schedule.count === 0;
  byId("replacement").hidden = true;
  byId("wishes-info").textContent = "";
  if (!schedule.slots) {
    byId("schedule").textContent = "No schedule to show.";
    return;
  }
  showCount(schedule.count);
  byId("index").value = index + 1;
  if (schedule.has_wishes) {
    byId("wishes-info").textContent = `Shifts against wishes: ${schedule.against_wishes}`;
  }
  shownSlots = schedule.slots;
  drawSchedule();
}

/** Draws the shown schedule. The changed slot and doctor are highlighted. */
function drawSchedule(changedSlot, changedDoctor) {
  // One table for every 7 days. A day has two slots, so it is 14 slots.
  const tables = [];
  for (let first = 0; first < shownSlots.length; first += 14) {
    tables.push(createTable(shownSlots.slice(first, first + 14), changedSlot, changedDoctor));
  }
  byId("schedule").replaceChildren(...tables);
}

function createTable(slots, changedSlot, changedDoctor) {
  const days = slots.filter((slot) => slot.shift === "day");
  const createName = (slot, name) => {
    const position = shownSlots.indexOf(slot);
    const button = create("button", { title: `Give ${name} a day off` }, name);
    if (position === changedSlot && name === changedDoctor) button.className = "changed";
    button.onclick = () => runAction(() => giveDayOff(position, name));
    return create("div", {}, button);
  };
  const row = (shift, label) => create("tr", { className: shift }, create("th", {}, label),
    ...slots.filter((slot) => slot.shift === shift).map((slot) => create("td", {},
      ...slot.doctors.map((name) => createName(slot, name)))));
  return create("table", {},
    create("tr", {}, create("th", {}, "Shift"),
      ...days.map((slot) => create("th", {}, slot.weekday,
        create("div", { className: "date" }, slot.date)))),
    row("day", "Day"), row("night", "Night"));
}

function showCount(count) {
  byId("count").textContent = `of ${count.toLocaleString("en")} saved`;
  byId("index").max = count;
  byId("previous").disabled = index === 0;
  byId("next").disabled = index >= count - 1;
}

async function goTo(newIndex) {
  const last = Number(byId("index").max) - 1;
  index = Math.min(Math.max(newIndex || 0, 0), last);
  await showSchedule();
}

// ---------- Lucky day ----------

/** Asks for a replacement. Without a slot the server chooses a random shift. */
async function giveDayOff(slot = null, doctor = null) {
  const schedule = shownSlots.map((s) => s.doctors);
  const result = await request("/replacement", { schedule, slot, doctor });
  if (result.candidates.length > 0) useReplacement(result, result.candidates[0]);
  else showReplacement(result, null);
}

/** Puts the chosen candidate into the table. */
function useReplacement(result, candidate) {
  const slot = shownSlots[result.slot];
  // The shift can already belong to another candidate the user tried before.
  const current = result.used ?? result.doctor;
  slot.doctors = slot.doctors.map((name) => (name === current ? candidate.name : name));
  result.used = candidate.name;
  drawSchedule(result.slot, candidate.name);
  if (byId("wishes-info").textContent !== "") {
    byId("wishes-info").textContent = `Shifts against wishes: ${candidate.against_wishes}`;
  }
  showReplacement(result, candidate);
}

/** Explains the change, offers the other candidates and the reasons why the rest cannot. */
function showReplacement(result, chosen) {
  const slot = shownSlots[result.slot];
  const text = `${result.doctor} gets a day off on ${slot.weekday} ${slot.date} (${slot.shift}).`;
  const box = byId("replacement");
  box.replaceChildren(create("p", {}, create("strong", {}, text), chosen
    ? ` ${chosen.name} takes the shift and now has ${chosen.shifts} in total.`
    : " Nobody can take the shift, so the schedule stays as it was."));

  const others = result.candidates.filter((c) => c !== chosen).map((candidate) => {
    const button = create("button", {}, `${candidate.name} (${candidate.shifts})`);
    button.onclick = () => useReplacement(result, candidate);
    return button;
  });
  if (others.length > 0) {
    box.append(create("div", { className: "row" },
      "Others who can, with their shifts:", ...others));
  }
  if (result.blocked.length > 0) {
    box.append(create("details", { open: chosen === null },
      create("summary", {}, "Who cannot and why"),
      create("ul", {}, ...result.blocked.map(
        ({ name, rule }) => create("li", {}, `${name}: ${describeRule(rule)}`)))));
  }
  if (chosen) {
    const back = create("button", {}, "Show the original schedule");
    back.onclick = () => runAction(showSchedule);
    box.append(back);
  }
  box.hidden = false;
}

/** Describes a rule in words, for example "Number of shifts (who: Eva, at most: 3)". */
function describeRule(rule) {
  const { type, ...fields } = rule;
  const parts = Object.entries(fields).map(([field, value]) => {
    const text = CHOICES[field]?.[value] ?? [value].flat().join(", ");
    return `${LABELS[field].split(" (")[0].toLowerCase()}: ${text}`;
  });
  return `${RULES[type].label} (${parts.join("; ")})`;
}

// ---------- Buttons ----------

for (const command of ["start", "restart"]) {
  onClick(command, async () => {
    await request(`/${command}`, readSettings());
    await updateStatus();
  });
}
for (const command of ["pause", "resume"]) {
  onClick(command, async () => {
    await request(`/${command}`, {});
    await updateStatus();
  });
}
onClick("quit", async () => {
  await request("/quit", {});
  clearTimeout(statusTimer);
  document.body.replaceChildren(create("header", {},
    create("h1", {}, "The application has ended. You can close this page.")));
});
onClick("load", loadSituation);
onClick("save", async () => {
  const name = byId("file-name").value.trim();
  const exists = [...byId("saved").options].some((option) => option.value === name);
  if (exists && !confirm(`Replace the saved situation "${name}"?`)) return;
  await request("/save", { name, situation: readForm() });
  await loadSavedNames(name);
});
onClick("add-doctor", () => {
  let number = doctors.length + 1;
  while (doctors.some((d) => d.name === `Doctor ${number}`)) number++;
  doctors.push({ name: `Doctor ${number}`, qualifications: [] });
  drawLists();
});
onClick("add-rule", () => {
  const type = byId("new-rule").value;
  const rule = { type, ...structuredClone(NEW_RULES[type]) };
  if (FOR_EVERYONE.includes(type)) rule.who = "everyone";
  else if (type !== "qualification") rule.who = doctors[0]?.name;
  rules.push(rule);
  drawLists();
});
onClick("add-wish", () => {
  wishes.push({ who: doctors[0]?.name, shift: "day" });
  drawLists();
});
onClick("previous", () => goTo(index - 1));
onClick("next", () => goTo(index + 1));
onClick("lucky", () => giveDayOff());
onClick("show-history", async () => {
  const runs = await request("/history");
  byId("history").replaceChildren(...runs.map((run) => {
    const text = `${run.file.slice(0, 19)}: ${run.title}, ${run.state}, found ${run.found}`;
    const tasks = Object.entries(run.unfinished).map(
      ([process, task]) => `process ${process} was searching task ${task}`);
    const crashed = run.state === "not ended properly";
    return create("li", {}, crashed
      ? `${text}. Last record ${run.last_record}: ${tasks.join(", ")}` : text);
  }));
  if (runs.length === 0) byId("history").textContent = "No runs yet.";
});
byId("index").addEventListener("change", () => goTo(byId("index").valueAsNumber - 1));
byId("mode").addEventListener("change", () => {
  const mode = byId("mode").value;
  byId("value-label").hidden = mode === "all";
  byId("value-name").textContent = mode === "limit" ? "Number of schedules" : "Seconds";
});

// ---------- Start of the page ----------

for (const [type, rule] of Object.entries(RULES)) {
  byId("new-rule").append(create("option", { value: type }, rule.label));
}
loadSavedNames("vo1").then(loadSituation).catch((error) => showMessage(error.message));
updateStatus();
