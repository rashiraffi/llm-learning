#!/usr/bin/env python3
"""Learning tracker: recomputes every score from the chapter files.

Source of truth: chapters/[0-9]*.md (checkboxes + [w=N] weights).
Everything else (progress lines, README index table, overall score) is generated.

  python3 track.py                  recompute everything + print status
  python3 track.py tick "text"      check off the one subtopic whose title contains "text"
  python3 track.py untick "text"    undo a tick
"""
import datetime
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(ROOT, "README.md")
NUM = r"(\d+(?:\.\d+)?)"
TOPIC_RE = re.compile(r"^##\s+(.*?)\s*\[w=" + NUM + r"\]\s*$")
SUB_RE = re.compile(r"^- \[([ xX])\]\s+(.*?)\s*\[w=" + NUM + r"\]")
WEIGHT_RE = re.compile(r"^<!--\s*weight:\s*" + NUM + r"\s*-->\s*$")
DONE_RE = re.compile(r"\s*— done \d{4}-\d{2}-\d{2}\s*$")
PROG_PREFIX = "> **Progress:"
CH_START, CH_END = "<!-- progress:start -->", "<!-- progress:end -->"
IDX_START, IDX_END = "<!-- index:start -->", "<!-- index:end -->"


class Sub:
    def __init__(self, idx, title, w, done):
        self.idx, self.title, self.w, self.done = idx, title, w, done


class Topic:
    def __init__(self, head, title, w):
        self.head, self.title, self.w, self.subs = head, title, w, []

    @property
    def pct(self):
        tot = sum(s.w for s in self.subs)
        return sum(s.w for s in self.subs if s.done) / tot if tot else 0.0


class Chapter:
    def __init__(self, path):
        self.path = path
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
                cur.subs.append(Sub(i, m.group(2).strip(), float(m.group(3)), m.group(1) in "xX"))
        name = os.path.basename(path)
        if self.title is None:
            sys.exit(f"{name}: missing '# Title' line")
        if self.weight is None:
            sys.exit(f"{name}: missing '<!-- weight: N -->' line")
        stripped = [l.strip() for l in self.lines]
        if stripped.count(CH_START) != stripped.count(CH_END) or stripped.count(CH_START) > 1:
            sys.exit(f"{name}: unbalanced progress markers")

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


def bar(p):
    n = max(0, min(10, round(p * 10)))
    return "█" * n + "░" * (10 - n)


def next_txt(ch):
    n = ch.next_up()
    return f"{n[0].title} › {n[1].title}" if n else "chapter complete"


def chapter_block(ch):
    return [
        f"**Chapter progress: {ch.pct * 100:.1f} / 100 pts** `{bar(ch.pct)}`",
        "",
        f"**Next up:** {next_txt(ch)}",
    ]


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


def render_index(chs):
    tw = sum(c.weight for c in chs)
    rows, overall = [], 0.0
    for c in chs:
        share = 100 * c.weight / tw if tw else 0.0
        pts = share * c.pct
        overall += pts
        link = os.path.relpath(c.path, ROOT).replace(os.sep, "/")
        rows.append(f"| [{cell(c.title)}]({link}) | {c.weight:g} | {share:.1f}% | "
                    f"`{bar(c.pct)}` {c.pct * 100:.0f}% | {pts:.1f} | {cell(next_txt(c))} |")
    block = [f"**Overall score: {overall:.1f} / 100** `{bar(overall / 100)}`", "",
             "| Chapter | Weight | Share | Progress | Points | Next up |",
             "|---|---:|---:|---|---:|---|"] + rows
    return overall, block


def write_if_changed(path, text):
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != text:
        open(path, "w", encoding="utf-8").write(text)


def load_all():
    paths = sorted(glob.glob(os.path.join(ROOT, "chapters", "[0-9]*.md")))
    return [Chapter(p) for p in paths]


def update_index(chs):
    overall, block = render_index(chs)
    text = open(INDEX, encoding="utf-8").read()
    if IDX_START not in text or IDX_END not in text:
        sys.exit(f"README.md: missing {IDX_START} / {IDX_END} markers")
    head, rest = text.split(IDX_START, 1)
    _, tail = rest.split(IDX_END, 1)
    write_if_changed(INDEX, head + IDX_START + "\n" + "\n".join(block) + "\n" + IDX_END + tail)
    return overall


def set_done(chs, needle, done):
    hits = [(c, s) for c in chs for t in c.topics for s in t.subs
            if needle.lower() in s.title.lower() and s.done != done]
    verb = "tick" if done else "untick"
    if len(hits) != 1:
        if not hits:
            sys.exit(f"no subtopic to {verb} matches {needle!r}")
        names = "\n  ".join(s.title for _, s in hits)
        sys.exit(f"{len(hits)} subtopics match {needle!r}, be more specific:\n  {names}")
    c, s = hits[0]
    ln = DONE_RE.sub("", c.lines[s.idx])
    ln = re.sub(r"^- \[[ xX]\]", "- [x]" if done else "- [ ]", ln, count=1)
    if done:
        ln = ln.rstrip() + f" — done {datetime.date.today().isoformat()}"
    c.lines[s.idx] = ln
    write_if_changed(c.path, "\n".join(c.lines))
    print(f"{verb}ed: {s.title}")


def main():
    args = sys.argv[1:]
    chs = load_all()
    if args:
        if args[0] not in ("tick", "untick") or len(args) != 2:
            sys.exit(__doc__)
        set_done(chs, args[1], args[0] == "tick")
        chs = load_all()
    for c in chs:
        write_if_changed(c.path, render_chapter(c))
    chs = load_all()
    overall = update_index(chs)
    print(f"Overall: {overall:.1f} / 100  {bar(overall / 100)}")
    for c in chs:
        print(f"  {c.title}: {c.pct * 100:.1f}%  (weight {c.weight:g})")
        for t in c.topics:
            print(f"    {t.pct * 100:4.0f}%  {t.title}")
        print(f"    next: {next_txt(c)}")


if __name__ == "__main__":
    main()
