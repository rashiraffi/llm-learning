#!/usr/bin/env python3
"""LLM learning tracker.

Syllabus (structure + weights) lives in chapters/[0-9]*.md.
Lessons (reading + check questions) live in lessons/[0-9]*.md.
Progress, answers, grading and activity live in data/progress.db (SQLite).
The chapter checkboxes, progress lines and the README index are a generated
mirror of the database, so the repo always shows the current score.

  python3 track.py                              sync + print status
  python3 track.py serve [--port 8765]          run the web app on 127.0.0.1
  python3 track.py tick "text"                  tick the one subtopic whose title contains text
  python3 track.py untick "text"                undo a tick
  python3 track.py checks                       list check questions and their state
  python3 track.py answer ID "text"             record an answer (ID like 01-what-training-is#2)
  python3 track.py grade ID VERDICT "feedback"  VERDICT: correct | partial | wrong
"""
import datetime
import glob
import json
import os
import re
import sqlite3
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(ROOT, "README.md")
DB_PATH = os.path.join(ROOT, "data", "progress.db")
APP_DIR = os.path.join(ROOT, "app")
NUM = r"(\d+(?:\.\d+)?)"
TOPIC_RE = re.compile(r"^##\s+(.*?)\s*\[w=" + NUM + r"\]\s*$")
SUB_RE = re.compile(r"^- \[([ xX])\]\s+(.*?)\s*\[w=" + NUM + r"\]")
WEIGHT_RE = re.compile(r"^<!--\s*weight:\s*" + NUM + r"\s*-->\s*$")
DONE_RE = re.compile(r"\s*— done (\d{4}-\d{2}-\d{2})\s*$")
CHAPTER_TAG = re.compile(r"^<!--\s*chapter:\s*(\S+)\s*-->\s*$")
CHECKS_HEAD = re.compile(r"^##\s+Checks\s*$")
CHECK_RE = re.compile(r"^(\d+)\.\s+(.*\S)\s*$")
PROG_PREFIX = "> **Progress:"
CH_START, CH_END = "<!-- progress:start -->", "<!-- progress:end -->"
IDX_START, IDX_END = "<!-- index:start -->", "<!-- index:end -->"
VERDICTS = ("correct", "partial", "wrong")
STATIC = {
    "index.html": "text/html; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
    "style.css": "text/css; charset=utf-8",
}


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def slug_of(path):
    return os.path.splitext(os.path.basename(path))[0]


def norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


# ---------------------------------------------------------------- syllabus

class Sub:
    def __init__(self, idx, title, w, done, done_at, key):
        self.idx, self.title, self.w = idx, title, w
        self.done, self.done_at, self.key = done, done_at, key


class Topic:
    def __init__(self, head, title, w):
        self.head, self.title, self.w, self.subs = head, title, w, []

    @property
    def pct(self):
        tot = sum(s.w for s in self.subs)
        return sum(s.w for s in self.subs if s.done) / tot if tot else 0.0


class Chapter:
    def __init__(self, path):
        self.path, self.slug = path, slug_of(path)
        self.lines = open(path, encoding="utf-8").read().split("\n")
        self.title, self.weight, self.topics = None, None, []
        cur = None
        for i, ln in enumerate(self.lines):
            if self.title is None and ln.startswith("# "):
                self.title = ln[2:].strip()
            m = WEIGHT_RE.match(ln)
            if m:
                self.weight = float(m.group(1))
            if ln.startswith("## "):
                m = TOPIC_RE.match(ln)
                cur = Topic(i, m.group(1), float(m.group(2))) if m else None
                if cur:
                    self.topics.append(cur)
                continue
            m = SUB_RE.match(ln)
            if m and cur:
                title = m.group(2).strip()
                d = DONE_RE.search(ln)
                cur.subs.append(Sub(i, title, float(m.group(3)), m.group(1) in "xX",
                                    d.group(1) if d else None, f"{self.slug}::{norm(title)}"))
        name = os.path.basename(path)
        if self.title is None:
            sys.exit(f"{name}: missing '# Title' line")
        if self.weight is None:
            sys.exit(f"{name}: missing '<!-- weight: N -->' line")
        stripped = [l.strip() for l in self.lines]
        if stripped.count(CH_START) != stripped.count(CH_END) or stripped.count(CH_START) > 1:
            sys.exit(f"{name}: unbalanced progress markers")

    def subs(self):
        return [s for t in self.topics for s in t.subs]

    def share(self, t):  # topic's share of the chapter, out of 100
        tw = sum(x.w for x in self.topics)
        return 100 * t.w / tw if tw else 0.0

    def topic_pts(self, t):
        return self.share(t) * t.pct

    @property
    def pct(self):  # 0..1
        return sum(self.topic_pts(t) for t in self.topics) / 100

    def next_up(self):
        for t in self.topics:
            for s in t.subs:
                if not s.done:
                    return t, s
        return None


def load_chapters():
    return [Chapter(p) for p in sorted(glob.glob(os.path.join(ROOT, "chapters", "[0-9]*.md")))]


def load_lessons():
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "lessons", "[0-9]*.md"))):
        slug, lines = slug_of(p), open(p, encoding="utf-8").read().split("\n")
        title, chapter, body, checks, in_checks = slug, None, [], [], False
        for ln in lines:
            m = CHAPTER_TAG.match(ln)
            if m:
                chapter = m.group(1)
                continue
            if ln.startswith("# ") and title == slug:
                title = ln[2:].strip()
                continue
            if ln.startswith("## "):
                in_checks = bool(CHECKS_HEAD.match(ln))
                if in_checks:
                    continue
            if in_checks:
                m = CHECK_RE.match(ln)
                if m:
                    checks.append({"id": f"{slug}#{m.group(1)}", "n": int(m.group(1)),
                                   "question": m.group(2)})
                continue
            body.append(ln)
        out.append({"slug": slug, "title": title, "chapter": chapter,
                    "body": "\n".join(body).strip(), "checks": checks})
    return out


# ---------------------------------------------------------------- mirror (db -> markdown)

def bar(p):
    n = max(0, min(10, round(p * 10)))
    return "█" * n + "░" * (10 - n)


def next_txt(ch):
    n = ch.next_up()
    return f"{n[0].title} › {n[1].title}" if n else "chapter complete"


def chapter_block(ch):
    return [f"**Chapter progress: {ch.pct * 100:.1f} / 100 pts** `{bar(ch.pct)}`", "",
            f"**Next up:** {next_txt(ch)}"]


def topic_line(ch, t):
    done = sum(1 for s in t.subs if s.done)
    return (f"> **Progress:** {ch.topic_pts(t):.1f} / {ch.share(t):.1f} pts "
            f"({t.pct * 100:.0f}%) · {done}/{len(t.subs)} subtopics")


def render_chapter(ch):
    lines, n = ch.lines, len(ch.lines)
    heads = {t.head: t for t in ch.topics}
    has_block = any(l.strip() == CH_START for l in lines)
    out, i = [], 0
    while i < n:
        ln = lines[i]
        if ln.strip() == CH_START:
            out += [CH_START] + chapter_block(ch) + [CH_END]
            while lines[i].strip() != CH_END:
                i += 1
            i += 1
            continue
        out.append(ln)
        if WEIGHT_RE.match(ln) and not has_block:
            out += ["", CH_START] + chapter_block(ch) + [CH_END]
        if i in heads:
            out.append(topic_line(ch, heads[i]))
            if i + 1 < n and lines[i + 1].startswith(PROG_PREFIX):
                i += 1
        i += 1
    return "\n".join(out)


def cell(s):
    return s.replace("|", "\\|")


def scores(chs):
    tw = sum(c.weight for c in chs)
    rows, overall = [], 0.0
    for c in chs:
        share = 100 * c.weight / tw if tw else 0.0
        pts = share * c.pct
        overall += pts
        rows.append((c, share, pts))
    return overall, rows


def update_index(chs):
    overall, rows = scores(chs)
    block = [f"**Overall score: {overall:.1f} / 100** `{bar(overall / 100)}`", "",
             "| Chapter | Weight | Share | Progress | Points | Next up |",
             "|---|---:|---:|---|---:|---|"]
    for c, share, pts in rows:
        link = os.path.relpath(c.path, ROOT).replace(os.sep, "/")
        block.append(f"| [{cell(c.title)}]({link}) | {c.weight:g} | {share:.1f}% | "
                     f"`{bar(c.pct)}` {c.pct * 100:.0f}% | {pts:.1f} | {cell(next_txt(c))} |")
    text = open(INDEX, encoding="utf-8").read()
    if IDX_START not in text or IDX_END not in text:
        sys.exit(f"README.md: missing {IDX_START} / {IDX_END} markers")
    head, rest = text.split(IDX_START, 1)
    _, tail = rest.split(IDX_END, 1)
    write_if_changed(INDEX, head + IDX_START + "\n" + "\n".join(block) + "\n" + IDX_END + tail)


def write_if_changed(path, text):
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != text:
        open(path, "w", encoding="utf-8").write(text)


def mirror(chs):
    for c in chs:
        for s in c.subs():
            ln = DONE_RE.sub("", c.lines[s.idx])
            ln = re.sub(r"^- \[[ xX]\]", "- [x]" if s.done else "- [ ]", ln, count=1)
            if s.done:
                ln = ln.rstrip() + f" — done {(s.done_at or now())[:10]}"
            c.lines[s.idx] = ln
        write_if_changed(c.path, render_chapter(c))
    update_index(chs)


# ---------------------------------------------------------------- database

SCHEMA = """
create table if not exists progress(key text primary key, done integer not null, done_at text);
create table if not exists checks(id text primary key, answer text, answered_at text,
                                  verdict text, feedback text, graded_at text);
create table if not exists events(id integer primary key autoincrement, at text not null,
                                  kind text not null, detail text not null);
"""


def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def log(con, kind, detail):
    con.execute("insert into events(at, kind, detail) values (?, ?, ?)", (now(), kind, detail))


def apply_progress(con, chs, bootstrap):
    rows = {r["key"]: r for r in con.execute("select * from progress")}
    for c in chs:
        for s in c.subs():
            r = rows.get(s.key)
            if r is not None:
                s.done, s.done_at = bool(r["done"]), r["done_at"]
            elif bootstrap:  # new subtopic: take its initial state from the markdown
                con.execute("insert into progress(key, done, done_at) values (?, ?, ?)",
                            (s.key, int(s.done), s.done_at if s.done else None))
    con.commit()


def sync():
    """Load the syllabus, apply db progress, regenerate the markdown mirror."""
    con = db()
    chs = load_chapters()
    apply_progress(con, chs, bootstrap=True)
    mirror(chs)
    chs = load_chapters()  # re-parse: the mirror may have shifted line numbers
    apply_progress(con, chs, bootstrap=False)
    return con, chs


def set_done(con, sub, done):
    con.execute("insert into progress(key, done, done_at) values (?, ?, ?) "
                "on conflict(key) do update set done = excluded.done, done_at = excluded.done_at",
                (sub.key, int(done), now() if done else None))
    log(con, "tick" if done else "untick", sub.title)
    con.commit()


def check_ids():
    return {k["id"] for L in load_lessons() for k in L["checks"]}


def record_answer(con, cid, answer):
    if cid not in check_ids():
        raise KeyError(cid)
    con.execute("insert into checks(id, answer, answered_at) values (?, ?, ?) "
                "on conflict(id) do update set answer = excluded.answer, "
                "answered_at = excluded.answered_at, verdict = null, feedback = null, graded_at = null",
                (cid, answer.strip(), now()))
    log(con, "answer", cid)
    con.commit()


def grade(con, cid, verdict, feedback):
    if cid not in check_ids():
        raise KeyError(cid)
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {', '.join(VERDICTS)}")
    con.execute("insert into checks(id, verdict, feedback, graded_at) values (?, ?, ?, ?) "
                "on conflict(id) do update set verdict = excluded.verdict, "
                "feedback = excluded.feedback, graded_at = excluded.graded_at",
                (cid, verdict, feedback.strip(), now()))
    log(con, "grade", f"{cid}: {verdict}")
    con.commit()


def state(con, chs):
    overall, rows = scores(chs)
    chapters = [{
        "slug": c.slug, "title": c.title, "weight": c.weight, "share": share, "pct": c.pct,
        "pts": pts, "next": next_txt(c),
        "topics": [{
            "title": t.title, "weight": t.w, "share": c.share(t), "pct": t.pct, "pts": c.topic_pts(t),
            "subs": [{"key": s.key, "title": s.title, "weight": s.w, "done": s.done,
                      "done_at": s.done_at} for s in t.subs],
        } for t in c.topics],
    } for c, share, pts in rows]
    answers = {r["id"]: dict(r) for r in con.execute("select * from checks")}
    lessons = load_lessons()
    for L in lessons:
        for k in L["checks"]:
            a = answers.get(k["id"], {})
            for f in ("answer", "answered_at", "verdict", "feedback", "graded_at"):
                k[f] = a.get(f)
    events = [dict(r) for r in con.execute(
        "select at, kind, detail from events order by id desc limit 50")]
    return {"overall": overall, "chapters": chapters, "lessons": lessons, "events": events}


# ---------------------------------------------------------------- web app

def serve(port):
    lock = threading.Lock()
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def snapshot(self):
            con, chs = sync()
            try:
                return state(con, chs)
            finally:
                con.close()

        def do_GET(self):
            if self.headers.get("Host") not in hosts:  # blocks DNS rebinding
                return self.send(403, {"error": "forbidden host"})
            path = self.path.split("?", 1)[0]
            if path == "/api/state":
                with lock:
                    return self.send(200, self.snapshot())
            name = "index.html" if path == "/" else path.lstrip("/")
            if name not in STATIC:
                return self.send(404, {"error": "not found"})
            with open(os.path.join(APP_DIR, name), "rb") as f:
                return self.send(200, f.read(), STATIC[name])

        def do_POST(self):
            # JSON-only + host check: other sites cannot post here without a CORS preflight.
            if self.headers.get("Host") not in hosts or \
                    not self.headers.get("Content-Type", "").startswith("application/json"):
                return self.send(403, {"error": "forbidden"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            except ValueError:
                return self.send(400, {"error": "bad json"})
            path = self.path.split("?", 1)[0]
            with lock:
                con, chs = sync()
                try:
                    if path == "/api/tick":
                        sub = next((s for c in chs for s in c.subs() if s.key == body.get("key")), None)
                        if sub is None:
                            return self.send(404, {"error": "unknown subtopic"})
                        set_done(con, sub, bool(body.get("done")))
                    elif path == "/api/answer":
                        record_answer(con, str(body.get("id")), str(body.get("answer") or ""))
                    else:
                        return self.send(404, {"error": "not found"})
                except KeyError:
                    return self.send(404, {"error": "unknown check"})
                finally:
                    con.close()
                return self.send(200, self.snapshot())

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"LLM learning tracker on http://127.0.0.1:{port}  (Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


# ---------------------------------------------------------------- cli

def print_status(chs):
    overall, _ = scores(chs)
    print(f"Overall: {overall:.1f} / 100  {bar(overall / 100)}")
    for c in chs:
        print(f"  {c.title}: {c.pct * 100:.1f}%  (weight {c.weight:g})")
        for t in c.topics:
            print(f"    {t.pct * 100:4.0f}%  {t.title}")
        print(f"    next: {next_txt(c)}")


def main():
    a = sys.argv[1:]
    if a[:1] == ["serve"]:
        port = int(a[2]) if len(a) == 3 and a[1] == "--port" else 8765
        sync()[0].close()
        return serve(port)
    con, chs = sync()
    try:
        if a[:1] in (["tick"], ["untick"]) and len(a) == 2:
            done = a[0] == "tick"
            hits = [s for c in chs for s in c.subs()
                    if a[1].lower() in s.title.lower() and s.done != done]
            if len(hits) != 1:
                names = "\n  ".join(s.title for s in hits)
                sys.exit(f"{len(hits)} subtopics to {a[0]} match {a[1]!r}" + (f":\n  {names}" if hits else ""))
            set_done(con, hits[0], done)
            print(f"{a[0]}ed: {hits[0].title}")
        elif a == ["checks"]:
            answers = {r["id"]: r for r in con.execute("select * from checks")}
            for L in load_lessons():
                for k in L["checks"]:
                    r = answers.get(k["id"])
                    st = (r["verdict"] or "answered") if r and r["answer"] else "open"
                    print(f"[{st:8}] {k['id']}: {k['question']}")
                    if r and r["answer"]:
                        print(f"           answer: {r['answer']}")
            return
        elif a[:1] == ["answer"] and len(a) == 3:
            record_answer(con, a[1], a[2])
        elif a[:1] == ["grade"] and len(a) == 4:
            grade(con, a[1], a[2], a[3])
        elif a:
            sys.exit(__doc__)
    except (KeyError, ValueError) as e:
        sys.exit(f"error: {e}")
    finally:
        con.close()
    con, chs = sync()
    con.close()
    print_status(chs)


if __name__ == "__main__":
    main()
