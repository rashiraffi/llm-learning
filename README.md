# Learning tracker

Goal: build LLM and fine-tuning knowledge from a software engineer's starting point, so real-world fine-tuning write-ups make sense.

## Score

<!-- index:start -->
**Overall score: 9.6 / 100** `█░░░░░░░░░`

| Chapter | Weight | Share | Progress | Points | Next up |
|---|---:|---:|---|---:|---|
| [Chapter 1 — How Models Are Trained](chapters/01-how-models-are-trained.md) | 100 | 100.0% | `█░░░░░░░░░` 10% | 9.6 | 1. Text → numbers › Tokenizer: text → token IDs (word pieces, not whole words) |
<!-- index:end -->

## How scoring works

- Each chapter file in `chapters/` lists topics (`## Title [w=N]`) and subtopics (`- [ ] Title [w=N]`).
- A ticked subtopic counts its weight. Topic % = ticked weight / total weight of its subtopics.
- A topic is worth its share of the chapter (out of 100) × its %. Chapter % works the same way over its topics.
- Overall score = sum over chapters of (chapter share × chapter %).
- Weights are relative at every level, so only ratios matter. A new chapter just needs a weight; shares renormalize.
- A subtopic is ticked when you have shown you understand it, not when it was explained to you.

## App

```
python3 track.py serve            # http://127.0.0.1:8765 (Python 3 standard library only)
```

The app shows the overall score, each chapter's topics with checkboxes, the lessons with their check questions (answer them in the page), and an activity log.

## Where things live

| Path | What | In git |
|---|---|---|
| `chapters/NN-*.md` | Syllabus: topics, subtopics, weights | yes |
| `lessons/NN-*.md` | Lesson text; numbered items under `## Checks` become check questions | yes |
| `data/progress.db` | SQLite: ticks, answers, grading, activity | no |
| `app/` | The web page | yes |

The database is the source of truth for progress. Every sync rewrites the chapter checkboxes, progress lines and the score above from it, so the repo always shows the current score. Edit structure and wording in the markdown; tick in the app or with the CLI. A hand-edited checkbox is overwritten on the next sync, unless the subtopic is new.

## CLI

```
python3 track.py                              # sync + print status
python3 track.py tick "loss"                  # tick the one subtopic whose title contains "loss"
python3 track.py untick "loss"                # undo
python3 track.py checks                       # list check questions and their state
python3 track.py answer ID "text"             # record an answer (ID like 01-what-training-is#2)
python3 track.py grade ID VERDICT "feedback"  # VERDICT: correct | partial | wrong
```

## Add a chapter or lesson

- Chapter: copy `chapters/_template.md` to `chapters/02-your-name.md`, fill it in, set its `<!-- weight: N -->`.
- Lesson: add `lessons/NN-name.md` with a `# Title`, a `<!-- chapter: <chapter-file-slug> -->` line, and an optional `## Checks` numbered list.

The app picks both up on the next page load.
