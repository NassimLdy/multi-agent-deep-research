"use strict";

// Research Owl page. Talks only to the backend's /api/ endpoints.

const AGENTS = [
  { key: "planner", name: "Planner", job: "Splits the question into parts" },
  { key: "search", name: "Search", job: "Finds sources on the web" },
  { key: "verifier", name: "Verifier", job: "Checks every source" },
  { key: "synthesizer", name: "Synthesizer", job: "Writes the report" },
];
const POLL_MS = 1500;
const HEALTH_MS = 30000;
const MAX_RETRIES = 3;

const $ = (id) => document.getElementById(id);
let token = storageGet("ro_token");
let jobId = storageGet("ro_job");
let pollTimer = null;

// ---------- Small helpers ----------

function storageGet(key) {
  try { return sessionStorage.getItem(key) || ""; } catch { return ""; }
}
function storageSet(key, value) {
  try { value ? sessionStorage.setItem(key, value) : sessionStorage.removeItem(key); } catch { /* private mode */ }
}
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function plural(n, word, many) {
  return n === 1 ? `1 ${word}` : `${n} ${many || word + "s"}`;
}

async function api(path, options = {}) {
  const headers = { Authorization: `Bearer ${token}` };
  if (options.body) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { ...options, headers });
  if (res.status === 401) {
    askForToken(token ? "That token wasn't accepted. Check RO_TOKEN in ~/.env." : "");
    throw new Error("unauthorised");
  }
  return res;
}

// ---------- Access token ----------

function askForToken(message) {
  $("token-error").textContent = message || "";
  if (!$("token-dialog").open) $("token-dialog").showModal();
  $("token-input").focus();
}

$("token-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const value = $("token-input").value.trim();
  if (value.length < 16) {
    $("token-error").textContent = "The token is at least 16 characters long.";
    return;
  }
  token = value;
  storageSet("ro_token", token);
  $("token-input").value = "";
  $("token-dialog").close();
  refreshHealth();
  if (jobId) poll();
});

// ---------- System status (backend, Llama, Slurm job) ----------

async function refreshHealth() {
  if (!token) return;
  try {
    const res = await api("/api/health");
    renderHealth(res.ok ? await res.json() : null);
  } catch (err) {
    if (err.message !== "unauthorised") renderHealth(null);
  }
}

function modelName(model) {
  if (!model) return "The model";
  const match = /^llama(\d+(?:\.\d+)?):(\d+)b/i.exec(model);
  return match ? `Llama ${match[1]} ${match[2]}B` : model;
}

function renderHealth(health) {
  const dot = $("status-dot");
  const text = $("status-text");
  const button = $("start-llm");
  button.hidden = true;
  if (!health) {
    dot.className = "dot dot-bad";
    text.textContent = "Can't reach the backend";
    return;
  }
  const slurm = health.slurm.state;
  if (health.llm.reachable) {
    dot.className = "dot dot-ok";
    text.textContent = `${modelName(health.llm.model)} running on OzSTAR · backend connected`;
  } else if (slurm === "pending" || slurm === "configuring") {
    dot.className = "dot dot-warn";
    text.textContent = "The model is waiting for a GPU on OzSTAR";
  } else if (slurm === "running") {
    dot.className = "dot dot-warn";
    text.textContent = "The model job is starting on OzSTAR";
  } else {
    dot.className = "dot dot-bad";
    text.textContent = "The model isn't running";
    button.hidden = slurm !== "none";
  }
}

$("start-llm").addEventListener("click", async () => {
  $("start-llm").disabled = true;
  try {
    const res = await api("/api/llm/start", { method: "POST" });
    const data = await res.json();
    $("status-text").textContent = res.ok
      ? "Model job submitted. It usually takes a few minutes to start."
      : data.error;
  } catch { /* token dialog already shown */ }
  $("start-llm").disabled = false;
  setTimeout(refreshHealth, 5000);
});

// ---------- Starting and following a research job ----------

$("question").addEventListener("input", () => {
  $("char-count").textContent = $("question").value.length;
  $("form-error").textContent = "";
});

$("question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("ask-form").requestSubmit();
  }
});

$("ask-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = $("question").value.trim();
  if (question.length < 5) {
    $("form-error").textContent = "Please write a question of at least 5 characters.";
    return;
  }
  if (!token) return askForToken("");
  setBusy(true);
  try {
    const res = await api("/api/research", { method: "POST", body: JSON.stringify({ question }) });
    const data = await res.json();
    if (res.status === 409 && data.job_id) {
      $("form-error").textContent = "A research job is already running, so here it is.";
      followJob(data.job_id);
    } else if (!res.ok) {
      $("form-error").textContent = data.error || "Something went wrong. Please try again.";
      setBusy(false);
    } else {
      followJob(data.job_id);
    }
  } catch (err) {
    if (err.message !== "unauthorised") $("form-error").textContent = "Can't reach the backend.";
    setBusy(false);
  }
});

function followJob(id) {
  jobId = id;
  storageSet("ro_job", id);
  poll();
}

async function poll() {
  clearTimeout(pollTimer);
  if (!jobId || !token) return;
  try {
    const res = await api(`/api/research/${encodeURIComponent(jobId)}`);
    if (res.status === 404) {
      jobId = "";
      storageSet("ro_job", "");
      setBusy(false);
      return;
    }
    const job = await res.json();
    render(job);
    if (job.state === "queued" || job.state === "running") {
      pollTimer = setTimeout(poll, POLL_MS);
    } else {
      setBusy(false);
    }
  } catch (err) {
    if (err.message !== "unauthorised") pollTimer = setTimeout(poll, POLL_MS * 2);
  }
}

function setBusy(busy) {
  $("run").disabled = busy;
  $("run").textContent = busy ? "Researching…" : "Start research";
}

// ---------- Drawing the page from a job ----------

// What a line from the agents means: ✓ checked, ✕ problem, ↺ sent back, – ignored
function classify(event) {
  const text = event.text.toLowerCase();
  if (event.agent === "orchestrator" && /^retry \d+\/\d+/.test(text)) return { mark: "↺", retry: true };
  if (event.agent === "search" && text.includes("search failed")) return { mark: "–" };
  if (event.agent === "verifier") {
    if (text.includes("answered by source")) return { mark: "✓" };
    if (text.includes("ignoring")) return { mark: "–" };
    if (/not answered|not in any source|skipped|no usable|retry/.test(text)) return { mark: "✕", bad: true };
  }
  return { mark: "" };
}

function visibleEvents(events) {
  return events.filter((e) => !(e.agent === "orchestrator" && / finished in /.test(e.text)));
}

function countRetries(events) {
  return events.filter((e) => classify(e).retry).length;
}

// Questions the verifier still couldn't answer when search ran out of tries
function openGaps(result) {
  if (!result || result.retry_count < (result.max_retries || MAX_RETRIES)) return [];
  const feedback = result.feedback || "";
  const gaps = [...feedback.matchAll(/No source answers: '(.+?)'(?:;|$)/g)].map((m) => m[1]);
  const disputes = feedback.split(";").map((p) => p.trim()).filter((p) => p.startsWith("Sources disagree"));
  return gaps.concat(disputes);
}

function render(job) {
  const running = job.state === "queued" || job.state === "running";
  const events = visibleEvents(job.events || []);
  if (!$("question").value) {
    $("question").value = job.question;
    $("char-count").textContent = job.question.length;
  }
  setBusy(running);
  renderSteps(job.state, events);
  renderActivity(events, running);
  renderOwl(job, events);
  $("in-progress").hidden = !running;
  renderReport(job);
}

function renderSteps(state, events) {
  const seen = new Set(events.map((e) => e.agent));
  const active = activeAgent(events);
  const retries = countRetries(events);
  const running = state === "queued" || state === "running";

  const items = AGENTS.map((agent) => {
    let status = "waiting";
    if (state === "done") status = "done";
    else if (running && agent.key === active) status = "active";
    else if (seen.has(agent.key)) status = "done";

    const li = el("li", `step is-${status}`);
    const rail = el("div", "step-rail");
    rail.append(el("span", "step-dot"), el("span", "step-line"));
    const text = el("div", "step-text");
    text.append(el("span", "step-name", agent.name),
                el("span", "step-note", status === "active" ? `${agent.job} · working now` : agent.job));
    if (agent.key === "verifier" && retries > 0) {
      text.append(el("span", "tag tag-yellow", `↺ Sent back to search ${retries} of ${MAX_RETRIES} times`));
    }
    li.append(rail, text);
    return li;
  });
  $("steps").replaceChildren(...items);
}

let shownLines = 0;   // how many Activity lines were already on screen, so only new ones slide in

function renderActivity(events, running) {
  const list = $("activity");
  $("activity-empty").hidden = events.length > 0 || running;
  list.hidden = events.length === 0 && !running;
  const atBottom = list.scrollHeight - list.scrollTop - list.clientHeight < 40;
  if (events.length < shownLines) shownLines = 0;   // a different job was loaded

  const rows = events.map((e, i) => {
    const kind = classify(e);
    const li = el("li", [kind.retry ? "is-retry" : "", i >= shownLines ? "is-new" : ""].join(" ").trim());
    const text = el("span", "");
    text.append(el("span", "agent", e.agent), document.createTextNode(" "), el("span", "text", e.text));
    li.append(el("span", `mark${kind.bad ? " is-bad" : ""}`, kind.mark), text);
    return li;
  });

  // While the job runs, the last row shows who is working, with three dots bobbing
  if (running) {
    const agent = AGENTS.find((a) => a.key === activeAgent(events)) || AGENTS[0];
    const li = el("li", "is-working");
    const dots = el("span", "mark working-dots");
    dots.setAttribute("aria-hidden", "true");
    dots.append(el("span", ""), el("span", ""), el("span", ""));
    li.append(dots, el("span", "text", `${agent.name} is working…`));
    rows.push(li);
  }

  list.replaceChildren(...rows);
  shownLines = events.length;
  if (atBottom) list.scrollTop = list.scrollHeight;
}

// The last of the four agents to print a line is the one working now
function activeAgent(events) {
  let active = null;
  for (const e of events) if (AGENTS.some((a) => a.key === e.agent)) active = e.agent;
  return active;
}

function renderOwl(job, events) {
  let says;
  const retries = countRetries(events);
  if (job.state === "failed") {
    says = `Something went wrong: ${job.error || "the research stopped"}. Check the model is running, then try again.`;
  } else if (job.state === "done") {
    const result = job.result || {};
    const gaps = openGaps(result);
    if (gaps.length) {
      says = `All done, but ${plural(gaps.length, "question")} still had no checked source after ${MAX_RETRIES} searches. I've listed ${gaps.length === 1 ? "it" : "them"} in the report instead of guessing.`;
    } else if (result.retry_count > 0) {
      says = `All done. It took ${plural(result.retry_count, "extra search", "extra searches")}, but every question now has a checked source.`;
    } else {
      says = "All done. Every question had a checked source on the first try.";
    }
  } else if (retries > 0) {
    says = `Still checking. I've sent search back ${retries} of ${MAX_RETRIES} times to look for missing answers.`;
  } else if (events.some((e) => e.agent === "verifier")) {
    says = "Reading the sources now. An answer only counts if I can find its exact words in a source.";
  } else {
    says = "Planning and searching. I'll check every source as soon as it arrives.";
  }
  $("owl-says").textContent = says;
}

function renderReport(job) {
  const done = job.state === "done" && job.result;
  $("report-empty").hidden = Boolean(done);
  $("report-body").hidden = !done;
  $("download").hidden = !done;
  if (!done) {
    $("report-waiting").textContent = job.state === "failed"
      ? "No report this time. The research didn't finish."
      : `Writing starts once the verifier is happy, or after ${MAX_RETRIES} searches.`;
    return;
  }
  const result = job.result;
  const gaps = openGaps(result);
  const sources = (result.sources || []).filter((s) => s && typeof s === "object");

  $("report-question").textContent = result.question;

  const chips = [el("span", result.retry_count > 0 ? "tag tag-yellow" : "tag tag-grey",
                    `${result.retry_count} of ${result.max_retries || MAX_RETRIES} search retries used`)];
  if (gaps.length) chips.push(el("span", "tag tag-red", `✕ ${plural(gaps.length, "open gap")}`));
  chips.push(el("span", "tag tag-grey", plural(sources.length, "source")));
  $("report-chips").replaceChildren(...chips);

  const parsed = parseReport(result.final_report || "", result.question || "");
  $("report-text").replaceChildren(...reportBlocks(parsed.blocks));

  $("gaps-section").hidden = gaps.length === 0;
  $("report-gaps").replaceChildren(...gaps.map((g) => el("li", "", `✕ ${g}`)));

  // The synthesizer's own numbered references, so [n] in the text matches; otherwise every source found
  const references = parsed.references.length
    ? parsed.references
    : sources.map((s, i) => ({ number: i + 1, title: s.title, url: s.url }));
  $("report-sources").replaceChildren(...references.map((r) => {
    const li = el("li", "");
    li.append(el("span", "ref-number", `[${r.number}]`), document.createTextNode(` ${r.title || "Untitled"} `));
    if (typeof r.url === "string" && /^https?:\/\//i.test(r.url)) {
      const a = el("a", "", r.url);
      a.href = r.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      li.append(a);
    }
    return li;
  }));
}

// The synthesizer's text as paragraphs, bullet lists and small headings
// The synthesizer writes Markdown ("## Summary", "### sub-question", "- fact [1]", "**bold**",
// and a "## References" list). Turn it into page elements. Built with textContent only, never innerHTML.
function parseReport(text, question) {
  const blocks = [];
  const references = [];
  let inReferences = false;
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line || /^[-*_=]+$/.test(line)) continue;
    const heading = line.match(/^(#{1,6})\s+(.*)$/);
    if (heading) {
      const level = heading[1].length;
      const title = heading[2].replace(/#+\s*$/, "").trim();
      inReferences = /^(references|sources)$/i.test(title);
      if (inReferences) continue;
      const lower = title.toLowerCase();
      if (level === 1 && !blocks.length && (lower.includes(question.toLowerCase()) || lower.startsWith("research report"))) continue;
      blocks.push({ kind: "heading", level, text: title });
      continue;
    }
    if (inReferences) {
      const ref = line.match(/^\[(\d+)\]\s*(.*?)(?:\s+-\s+(https?:\/\/\S+))?$/);
      if (ref) references.push({ number: Number(ref[1]), title: ref[2], url: ref[3] || "" });
      continue;
    }
    if (/^report:/i.test(line)) continue;
    const bullet = line.match(/^(?:[-*+]|\d+[.)])\s+(.*)$/);
    if (bullet) blocks.push({ kind: "bullet", text: bullet[1] });
    else if (line.endsWith(":") && line.length < 60) blocks.push({ kind: "heading", level: 2, text: line.slice(0, -1) });
    else blocks.push({ kind: "para", text: line });
  }
  return { blocks, references };
}

// "**bold** and [2]" -> <strong>bold</strong> and <sup>[2]</sup>, as safe text nodes
function inlineNodes(text) {
  const nodes = [];
  for (const piece of text.split(/(\*\*.+?\*\*|__.+?__)/)) {
    if (!piece) continue;
    const bold = /^(\*\*|__).+\1$/.test(piece);
    const plain = (bold ? piece.slice(2, -2) : piece)
      .replace(/`([^`]*)`/g, "$1")
      .replace(/(^|[^\w*])\*([^*]+)\*(?!\w)/g, "$1$2");
    for (const bit of plain.split(/(\[\d+\])/)) {
      if (!bit) continue;
      if (/^\[\d+\]$/.test(bit)) nodes.push(el("sup", "cite", bit));
      else nodes.push(bold ? el("strong", "", bit) : document.createTextNode(bit));
    }
  }
  return nodes;
}

function reportBlocks(blocks) {
  const out = [];
  let list = null;
  for (const block of blocks) {
    if (block.kind === "bullet") {
      if (!list) { list = el("ul", ""); out.push(list); }
      const li = el("li", "");
      li.append(...inlineNodes(block.text));
      list.append(li);
      continue;
    }
    list = null;
    if (block.kind === "heading") {
      out.push(el(block.level <= 2 ? "h4" : "h5", "", block.text.replace(/\*\*|__|`/g, "")));
    } else {
      const p = el("p", "");
      p.append(...inlineNodes(block.text));
      out.push(p);
    }
  }
  return out.length ? out : [el("p", "muted", "The report was empty.")];
}

$("download").addEventListener("click", async () => {
  try {
    const res = await api(`/api/research/${encodeURIComponent(jobId)}/report`);
    if (!res.ok) return;
    const url = URL.createObjectURL(await res.blob());
    const link = el("a", "");
    link.href = url;
    link.download = `research-owl-report-${jobId}.docx`;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch { /* token dialog already shown */ }
});

// ---------- Start ----------

renderSteps("idle", []);
if (!token) {
  askForToken("");
} else {
  refreshHealth();
  if (jobId) poll();
}
setInterval(refreshHealth, HEALTH_MS);