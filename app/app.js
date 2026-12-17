"use strict";

let S = null;            // last state from the server
const drafts = {};       // unsaved answer text, keyed by check id

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (p) => `${Math.round(p * 100)}%`;
const pts = (n) => n.toFixed(1);
const day = (iso) => (iso || "").slice(0, 10);
const localDay = (d) => d.toLocaleDateString("en-CA");          // YYYY-MM-DD in local time
const shortDate = (ymd) => new Date(`${ymd}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
const meter = (p, label) =>
  `<span class="meter" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(p * 100)}" aria-label="${esc(label)}"><i style="width:${(p * 100).toFixed(1)}%"></i></span>`;

// ---------------------------------------------------------------- tiny markdown renderer

function inline(s) {
  return esc(s).split(/(`[^`]+`)/).map((part) =>
    part.length > 1 && part.startsWith("`") && part.endsWith("`")
      ? `<code>${part.slice(1, -1)}</code>`
      : part
          .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
          .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
  ).join("");
}

function md(src) {
  const L = src.replace(/\r/g, "").split("\n");
  const out = [];
  let para = [];
  const flush = () => { if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = []; } };
  const row = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  let i = 0;
  while (i < L.length) {
    const l = L[i];
    let m;
    if (/^```/.test(l)) {
      flush();
      const buf = [];
      i++;
      while (i < L.length && !/^```/.test(L[i])) buf.push(L[i++]);
      i++;
      out.push(`<pre><code>${esc(buf.join("\n"))}</code></pre>`);
    } else if ((m = l.match(/^(#{1,4})\s+(.*)$/))) {
      flush();
      const n = Math.min(m[1].length + 1, 5);
      out.push(`<h${n}>${inline(m[2])}</h${n}>`);
      i++;
    } else if (/^\|/.test(l) && i + 1 < L.length && /^\|[\s:|-]+$/.test(L[i + 1].trim())) {
      flush();
      const head = row(l);
      const body = [];
      i += 2;
      while (i < L.length && /^\|/.test(L[i])) body.push(row(L[i++]));
      out.push(`<table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${
        body.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
    } else if (/^>\s?/.test(l)) {
      flush();
      const buf = [];
      while (i < L.length && /^>\s?/.test(L[i])) buf.push(L[i++].replace(/^>\s?/, ""));
      out.push(`<blockquote>${md(buf.join("\n"))}</blockquote>`);
    } else if (/^\s*([-*]|\d+\.)\s+/.test(l)) {
      flush();
      const ordered = /^\s*\d+\./.test(l);
      const re = ordered ? /^\s*\d+\.\s+/ : /^\s*[-*]\s+/;
      const items = [];
      while (i < L.length && re.test(L[i])) items.push(L[i++].replace(re, ""));
      const t = ordered ? "ol" : "ul";
      out.push(`<${t}>${items.map((x) => `<li>${inline(x)}</li>`).join("")}</${t}>`);
    } else if (!l.trim() || /^<!--.*-->\s*$/.test(l)) {
      flush();
      i++;
    } else {
      para.push(l.trim());
      i++;
    }
  }
  flush();
  return out.join("\n");
}

// ---------------------------------------------------------------- data

async function api(path, body) {
  const opts = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {};
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
  S = data;
  render();
}

function toast(msg) {
  let t = $("#toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; t.setAttribute("role", "status"); document.body.append(t); }
  t.textContent = msg;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.remove(), 4000);
}

const STATUSES = [
  ["correct", "Correct"], ["partial", "Partly right"], ["wrong", "Not yet"],
  ["answered", "Awaiting review"], ["open", "Open"],
];
const STATUS_TEXT = Object.fromEntries(STATUSES);
const checkStatus = (k) => (k.answer ? (k.verdict || "answered") : "open");
const openCount = (L) => L.checks.filter((k) => !k.answer).length;
const allChecks = () => S.lessons.flatMap((L) => L.checks);
const allSubs = () => S.chapters.flatMap((c) => c.topics.flatMap((t) => t.subs));

// Each done subtopic's contribution to the overall score, with the day it was ticked.
function earned() {
  const out = [];
  for (const c of S.chapters) for (const t of c.topics) {
    const W = t.subs.reduce((a, s) => a + s.weight, 0) || 1;
    for (const s of t.subs) if (s.done) out.push({ day: day(s.done_at), pts: (c.share / 100) * t.share * (s.weight / W) });
  }
  return out;
}

// Overall score at the end of each of the last 14 days; null before the tracker had any record.
function timeline() {
  const got = earned();
  const seen = [...got.map((g) => g.day), ...S.events.map((e) => day(e.at))].filter(Boolean).sort();
  const start = seen[0];
  const days = [];
  for (let i = 13; i >= 0; i--) { const d = new Date(); d.setDate(d.getDate() - i); days.push(localDay(d)); }
  return days.map((d) => ({
    day: d,
    v: start && d >= start ? got.filter((g) => g.day && g.day <= d).reduce((a, g) => a + g.pts, 0) : null,
  }));
}

// ---------------------------------------------------------------- routing

function route() {
  const [kind, slug] = location.hash.replace(/^#\/?/, "").split("/");
  if (kind === "lesson" && S.lessons.some((l) => l.slug === slug)) return { kind, slug };
  if (kind === "chapter" && S.chapters.some((c) => c.slug === slug)) return { kind, slug };
  if (["chapters", "lessons", "activity"].includes(kind)) return { kind };
  return { kind: "home" };
}

function renderTop(r) {
  const open = S.lessons.reduce((a, L) => a + openCount(L), 0);
  const cur = (k) => (k.includes(r.kind) ? ' aria-current="page"' : "");
  $("#nav").innerHTML = `
    <a href="#/"${cur(["home"])}>Dashboard</a>
    <a href="#/chapters"${cur(["chapters", "chapter"])}>Syllabus</a>
    <a href="#/lessons"${cur(["lessons", "lesson"])}>Lessons${open ? ` <span class="count" aria-label="${open} open checks">${open}</span>` : ""}</a>
    <a href="#/activity"${cur(["activity"])}>Activity</a>`;
  $("#mini").innerHTML = `${pts(S.overall)} <span>/ 100</span>`;
}

// ---------------------------------------------------------------- pieces

function ring(p) {
  const r = 70, C = 2 * Math.PI * r;
  return `
    <div class="ring" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pts(p * 100)}" aria-label="Overall score">
      <svg viewBox="0 0 168 168" aria-hidden="true">
        <circle class="trk" cx="84" cy="84" r="${r}" fill="none" stroke-width="14"/>
        <circle class="val" cx="84" cy="84" r="${r}" fill="none" stroke-width="14" stroke-linecap="round"
          stroke-dasharray="${C.toFixed(2)}" stroke-dashoffset="${(C * (1 - Math.min(p, 1))).toFixed(2)}"/>
      </svg>
      <div class="lbl"><b>${pts(p * 100)}</b><span>of 100</span></div>
    </div>`;
}

function segBar(checks) {
  const n = {};
  for (const k of checks) n[checkStatus(k)] = (n[checkStatus(k)] || 0) + 1;
  const present = STATUSES.filter(([s]) => n[s]);
  const label = present.map(([s, t]) => `${n[s]} ${t.toLowerCase()}`).join(", ");
  return `
    <div class="seg" role="img" aria-label="${esc(label)}">${present.map(([s]) =>
      `<i class="s-${s}" style="flex:${n[s]}"></i>`).join("")}</div>
    <ul class="legend">${present.map(([s, t]) =>
      `<li><span class="sw s-${s}"></span><b>${n[s]}</b> ${t}</li>`).join("")}</ul>`;
}

const ICON = { tick: "✓", untick: "↺", answer: "✎", grade: "★" };
const VERB = { tick: "Ticked", untick: "Unticked", answer: "Answered", grade: "Graded" };
const VERDICT = { correct: "correct", partial: "partly right", wrong: "not yet" };
// "00-diagnostic#12: wrong" -> "Lesson 0, check 12 · not yet"
function eventText(detail) {
  return esc(detail)
    .replace(/^([\w-]+)#(\d+)/, (all, slug, n) => {
      const L = S.lessons.find((x) => x.slug === slug);
      return L ? `${esc(L.title.split(" — ")[0])}, check ${n}` : all;
    })
    .replace(/: (correct|partial|wrong)$/, (_, v) => ` · ${VERDICT[v]}`);
}
function feed(events) {
  if (!events.length) return `<p class="muted">Nothing yet.</p>`;
  return `<ul class="feed">${events.map((e) => `
    <li><span class="ic" aria-hidden="true">${ICON[e.kind] || "•"}</span>
      <div><strong>${esc(VERB[e.kind] || e.kind)}</strong> ${eventText(e.detail)}
      <time datetime="${esc(e.at)}">${esc(e.at.replace("T", " ").slice(0, 16))}</time></div></li>`).join("")}</ul>`;
}

// ---------------------------------------------------------------- views

function viewHome() {
  const subs = allSubs(), checks = allChecks();
  const done = subs.filter((s) => s.done).length;
  const answered = checks.filter((k) => k.answer).length;
  const by = (v) => checks.filter((k) => k.verdict === v).length;
  const graded = checks.filter((k) => k.verdict).length;
  const tl = timeline();
  const since = localDay(new Date(Date.now() - 13 * 864e5));
  const active = new Set(S.events.map((e) => day(e.at)).filter((d) => d >= since)).size;
  const ch = S.chapters.find((c) => c.pct < 1) || S.chapters[0];
  const todo = S.lessons.find((L) => openCount(L));

  return `
    <div class="page-head"><h1>Dashboard</h1><div class="muted">Your progress across ${S.chapters.length} chapter${S.chapters.length === 1 ? "" : "s"} and ${S.lessons.length} lessons.</div></div>

    <div class="grid g-hero">
      <section class="card hero">
        ${ring(S.overall / 100)}
        <div>
          <h2>Overall score</h2>
          <div class="muted">Points earned by ticking subtopics you have shown you understand.</div>
          ${ch ? `<div class="next"><b>Next up</b>${esc(ch.next)}</div>` : ""}
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${ch ? `<a class="btn" href="#/chapter/${esc(ch.slug)}">Open chapter</a>` : ""}
            ${todo ? `<a class="btn ghost" href="#/lesson/${esc(todo.slug)}">Answer checks (${openCount(todo)})</a>` : ""}
          </div>
        </div>
      </section>
      <section class="kpis" aria-label="Key numbers">
        <div class="card tile"><span class="lab">Subtopics done</span><span class="v">${done} <small>/ ${subs.length}</small></span><span class="cap">${pct(done / (subs.length || 1))} of the syllabus</span></div>
        <div class="card tile"><span class="lab">Checks answered</span><span class="v">${answered} <small>/ ${checks.length}</small></span><span class="cap">${answered - graded} waiting for review</span></div>
        <div class="card tile"><span class="lab">Correct answers</span><span class="v">${by("correct")} <small>/ ${graded} graded</small></span><span class="cap">${by("partial")} partly right · ${by("wrong")} not yet</span></div>
        <div class="card tile"><span class="lab">Active days</span><span class="v">${active} <small>/ 14</small></span><span class="cap">in the last two weeks</span></div>
      </section>
    </div>

    <div class="grid g-2" style="margin-top:16px">
      <section class="card">
        <div class="card-head"><h2>Score over the last 14 days</h2></div>
        <p class="sub">Overall score at the end of each day.</p>
        <div class="chart" id="chart"></div>
        <details class="tv"><summary>Show as table</summary>
          <table><thead><tr><th>Day</th><th>Score</th></tr></thead><tbody>${tl.filter((p) => p.v != null).map((p) =>
            `<tr><td>${esc(shortDate(p.day))}</td><td>${pts(p.v)}</td></tr>`).join("")}</tbody></table>
        </details>
      </section>
      <section class="card">
        <div class="card-head"><h2>Recent activity</h2><a class="small" href="#/activity">All</a></div>
        <p class="sub">Latest ticks, answers and grades.</p>
        ${feed(S.events.slice(0, 6))}
      </section>
    </div>

    <div class="grid g-even" style="margin-top:16px">
      <section class="card">
        <h2>Where the points are</h2>
        <p class="sub">Points earned per topic, out of what the topic is worth in its chapter.</p>
        ${S.chapters.map((c) => `
          ${S.chapters.length > 1 ? `<h3 class="small muted">${esc(c.title)}</h3>` : ""}
          <ul class="meters">${c.topics.map((t) => `
            <li><span>${esc(t.title)}</span>${meter(t.pct, t.title)}<span class="fig">${pts(t.pts)} <span>/ ${pts(t.share)}</span></span></li>`).join("")}
          </ul>`).join("")}
      </section>
      <section class="card">
        <h2>Lesson checks</h2>
        <p class="sub">Where each lesson's check questions stand.</p>
        ${S.lessons.map((L) => `
          <div class="lesson-row">
            <div class="card-head"><a class="t" href="#/lesson/${esc(L.slug)}">${esc(L.title)}</a><span class="small muted">${L.checks.length} checks</span></div>
            ${segBar(L.checks)}
          </div>`).join("")}
      </section>
    </div>`;
}

function viewChapters() {
  return `
    <div class="page-head"><h1>Syllabus</h1><div class="muted">Chapters, weighted into the overall score.</div></div>
    <div class="grid g-cards">${S.chapters.map((c) => {
      const subs = c.topics.flatMap((t) => t.subs);
      return `
      <section class="card">
        <div class="card-head"><h2>${esc(c.title)}</h2><strong>${pct(c.pct)}</strong></div>
        <p class="sub">${subs.filter((s) => s.done).length} of ${subs.length} subtopics · ${pts(c.share)}% of the overall score</p>
        ${meter(c.pct, c.title)}
        <div class="next"><b>Next up</b>${esc(c.next)}</div>
        <a class="btn" href="#/chapter/${esc(c.slug)}">Open</a>
      </section>`;
    }).join("")}</div>`;
}

function viewChapter(slug) {
  const c = S.chapters.find((x) => x.slug === slug);
  return `
    <div class="page-head"><a class="small" href="#/chapters">← Syllabus</a><h1>${esc(c.title)}</h1>
      <div class="muted">${pts(c.pct * 100)} / 100 points · ${pts(c.share)}% of the overall score</div></div>
    <section class="card">
      ${meter(c.pct, `${c.title} progress`)}
      <div class="next" style="margin-bottom:0"><b>Next up</b>${esc(c.next)}</div>
    </section>
    <div class="grid g-even" style="margin-top:16px">${c.topics.map((t) => {
      const doneN = t.subs.filter((s) => s.done).length;
      return `
      <section class="card topic">
        <div class="card-head"><h2>${esc(t.title)}</h2><span class="small muted">${doneN}/${t.subs.length}</span></div>
        ${meter(t.pct, `${t.title} progress`)}
        <div class="small muted">${pts(t.pts)} of ${pts(t.share)} points</div>
        <ul class="subs">${t.subs.map((s) => `
          <li class="${s.done ? "done" : ""}"><label>
            <input type="checkbox" data-key="${esc(s.key)}" ${s.done ? "checked" : ""}>
            <span class="t">${inline(s.title)}</span>
            <span class="w">${s.done ? `${esc(shortDate(day(s.done_at)))}<br>` : ""}weight ${s.weight}</span>
          </label></li>`).join("")}
        </ul>
      </section>`;
    }).join("")}</div>`;
}

function viewLessons() {
  return `
    <div class="page-head"><h1>Lessons</h1><div class="muted">Read, then answer the checks in your own words.</div></div>
    <div class="grid g-cards">${S.lessons.map((L) => `
      <section class="card">
        <div class="card-head"><h2>${esc(L.title)}</h2>${openCount(L) ? `<span class="count">${openCount(L)}</span>` : ""}</div>
        <p class="sub">${L.checks.length} checks${openCount(L) ? ` · ${openCount(L)} open` : ""}</p>
        ${segBar(L.checks)}
        <div style="margin-top:14px"><a class="btn" href="#/lesson/${esc(L.slug)}">${openCount(L) ? "Continue" : "Review"}</a></div>
      </section>`).join("")}</div>`;
}

function viewLesson(slug) {
  const L = S.lessons.find((x) => x.slug === slug);
  return `
    <div class="page-head"><a class="small" href="#/lessons">← Lessons</a><h1>${esc(L.title)}</h1></div>
    <section class="card article">${md(L.body)}</section>
    ${L.checks.length ? `
      <div class="page-head" style="margin-top:28px"><h1 style="font-size:20px">Checks</h1>
        <div class="muted">Answer in your own words. Saved answers wait for review; feedback shows here once graded.</div></div>
      <div class="stack" style="margin-top:0">${L.checks.map((k) => {
        const st = checkStatus(k);
        const value = drafts[k.id] ?? k.answer ?? "";
        return `
        <section class="card check">
          <header><h3 id="q-${esc(k.id)}">${k.n}. ${inline(k.question)}</h3>
            <span class="status"><span class="sw s-${st}"></span>${STATUS_TEXT[st]}</span></header>
          <textarea data-id="${esc(k.id)}" aria-labelledby="q-${esc(k.id)}" placeholder="Your answer">${esc(value)}</textarea>
          <div class="actions">
            <button type="button" class="btn" data-save="${esc(k.id)}">${k.answer ? "Update answer" : "Save answer"}</button>
            ${k.answered_at ? `<span class="muted small">Saved ${esc(shortDate(day(k.answered_at)))}</span>` : ""}
          </div>
          ${k.feedback ? `<div class="feedback"><strong>Feedback:</strong> ${inline(k.feedback)}</div>` : ""}
        </section>`;
      }).join("")}</div>` : ""}`;
}

function viewActivity() {
  return `
    <div class="page-head"><h1>Activity</h1><div class="muted">The last ${S.events.length} changes.</div></div>
    <section class="card">${feed(S.events)}</section>`;
}

// ---------------------------------------------------------------- score chart (SVG, crosshair + tooltip)

function drawChart() {
  const box = $("#chart");
  if (!box) return;
  const data = timeline();
  const W = Math.max(box.clientWidth, 280), H = 220;
  const m = { l: 34, r: 46, t: 12, b: 26 };
  const x = (i) => m.l + (i * (W - m.l - m.r)) / (data.length - 1);
  const y = (v) => m.t + (1 - v / 100) * (H - m.t - m.b);
  const pts_ = data.map((d, i) => ({ ...d, i })).filter((d) => d.v != null);
  const line = pts_.map((d, k) => `${k ? "L" : "M"}${x(d.i).toFixed(1)},${y(d.v).toFixed(1)}`).join("");
  const area = pts_.length > 1
    ? `${line}L${x(pts_.at(-1).i).toFixed(1)},${y(0)}L${x(pts_[0].i).toFixed(1)},${y(0)}Z` : "";
  const last = pts_.at(-1);
  const xt = [0, 7, 13];
  box.innerHTML = `
    <svg width="${W}" height="${H}" tabindex="0" role="img"
      aria-label="Overall score per day for the last 14 days. ${last ? `Now ${pts(last.v)} out of 100.` : "No data yet."} Use arrow keys to read each day.">
      ${[0, 25, 50, 75, 100].map((v) => `
        <line class="${v ? "gl" : "base"}" x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/>
        <text class="tick" x="${m.l - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("")}
      ${xt.map((i) => `<text class="tick" x="${x(i)}" y="${H - 6}" text-anchor="${i === 0 ? "start" : i === 13 ? "end" : "middle"}">${esc(shortDate(data[i].day))}</text>`).join("")}
      ${area ? `<path class="ar" d="${area}"/>` : ""}
      ${pts_.length > 1 ? `<path class="ln" d="${line}"/>` : ""}
      <line class="xh" id="xh" y1="${m.t}" y2="${y(0)}" visibility="hidden"/>
      ${last ? `<circle class="dot" cx="${x(last.i)}" cy="${y(last.v)}" r="5"/>
        <text class="end" x="${x(last.i) + 9}" y="${y(last.v) + 4}">${pts(last.v)}</text>` : ""}
      <circle class="dot" id="hd" r="5" visibility="hidden"/>
    </svg>`;

  const svg = box.querySelector("svg"), xh = $("#xh"), hd = $("#hd"), tip = $("#tip");
  let cur = last ? last.i : -1;
  const show = (i, cx, cy) => {
    const d = data[i];
    cur = i;
    xh.setAttribute("x1", x(i)); xh.setAttribute("x2", x(i)); xh.setAttribute("visibility", "visible");
    if (d.v != null) { hd.setAttribute("cx", x(i)); hd.setAttribute("cy", y(d.v)); hd.setAttribute("visibility", "visible"); }
    else hd.setAttribute("visibility", "hidden");
    tip.replaceChildren();
    const b = document.createElement("b");
    b.textContent = d.v == null ? "No record" : `${pts(d.v)} / 100`;
    const s = document.createElement("span");
    s.innerHTML = '<span class="k"></span>';
    s.append(document.createTextNode(`Score · ${shortDate(d.day)}`));
    tip.append(b, s);
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.left = `${Math.min(cx + 14, innerWidth - r.width - 8)}px`;
    tip.style.top = `${Math.max(cy - r.height - 10, 8)}px`;
  };
  const hide = () => { tip.hidden = true; xh.setAttribute("visibility", "hidden"); hd.setAttribute("visibility", "hidden"); };
  svg.addEventListener("pointermove", (e) => {
    const rb = svg.getBoundingClientRect();
    const px = e.clientX - rb.left;
    const i = Math.max(0, Math.min(data.length - 1, Math.round(((px - m.l) / (W - m.l - m.r)) * (data.length - 1))));
    show(i, e.clientX, e.clientY);
  });
  svg.addEventListener("pointerleave", hide);
  svg.addEventListener("blur", hide);
  const atKey = (i) => { const rb = svg.getBoundingClientRect(); show(i, rb.left + x(i), rb.top + y(data[i].v ?? 0)); };
  svg.addEventListener("focus", () => atKey(cur < 0 ? data.length - 1 : cur));
  svg.addEventListener("keydown", (e) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step) return;
    e.preventDefault();
    atKey(Math.max(0, Math.min(data.length - 1, (cur < 0 ? data.length - 1 : cur) + step)));
  });
}

let lastW = 0;
new ResizeObserver(() => {
  const w = $("#main").clientWidth;
  if (w !== lastW) { lastW = w; drawChart(); }
}).observe(document.body);

// ---------------------------------------------------------------- render

function render() {
  if (!S) return;
  const r = route();
  renderTop(r);
  $("#main").innerHTML =
    r.kind === "chapters" ? viewChapters()
    : r.kind === "chapter" ? viewChapter(r.slug)
    : r.kind === "lessons" ? viewLessons()
    : r.kind === "lesson" ? viewLesson(r.slug)
    : r.kind === "activity" ? viewActivity()
    : viewHome();
  $("#tip").hidden = true;
  drawChart();
}

// ---------------------------------------------------------------- events

document.addEventListener("change", async (e) => {
  const key = e.target.dataset && e.target.dataset.key;
  if (!key) return;
  e.target.disabled = true;
  try { await api("/api/tick", { key, done: e.target.checked }); }
  catch (err) { toast(err.message); render(); }
});

document.addEventListener("input", (e) => {
  const id = e.target.dataset && e.target.dataset.id;
  if (id) drafts[id] = e.target.value;
});

document.addEventListener("click", async (e) => {
  const id = e.target.dataset && e.target.dataset.save;
  if (!id) return;
  const box = document.querySelector(`textarea[data-id="${CSS.escape(id)}"]`);
  if (!box.value.trim()) return toast("Write an answer first");
  e.target.disabled = true;
  try { await api("/api/answer", { id, answer: box.value }); delete drafts[id]; render(); }
  catch (err) { toast(err.message); e.target.disabled = false; }
});

window.addEventListener("hashchange", () => { render(); window.scrollTo(0, 0); });

api("/api/state").catch((err) => { $("#main").innerHTML = `<p>Could not load: ${esc(err.message)}</p>`; });
