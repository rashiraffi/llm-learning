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

## Use

```
python3 track.py                  # recompute everything, print status
python3 track.py tick "loss"      # tick the one subtopic whose title contains "loss"
python3 track.py untick "loss"    # undo
```

Ticking by hand in a chapter file also works. Run `python3 track.py` afterwards to refresh every score.

## Add a chapter

Copy `chapters/_template.md` to `chapters/02-your-name.md`, fill it in, set its `<!-- weight: N -->`, and run `python3 track.py`.
