# Lesson 1 — What training is
<!-- chapter: 01-how-models-are-trained -->

## Two fixes first

**Tokenizer vs embedding.** These are two separate steps. The tokenizer splits text into chunks (whole words or word pieces) and maps each chunk to an integer ID. A lookup table inside the model then turns each ID into a vector of numbers. That table is the embedding.

**Context window vs knowledge.** A bigger window means more text is visible at once. It does not mean the model knows more: knowledge lives in the weights.

**RAG vs fine-tuning.** Cost matters, but the main reason to pick RAG for facts that change is that fine-tuning is poor at storing facts reliably and hard to update. Fine-tuning is better at changing behavior and output format.

## The model is a function with tunable constants

Think of a model as a function with billions of tunable constants: the parameters. Given "The capital of France is ___", it outputs a probability for every token in its vocabulary:

```
Paris 0.40 · Lyon 0.05 · banana 0.0001 · ...
```

The correct next token is "Paris". **Loss** is a number for how wrong the model was. It is lower when the correct token gets a higher probability.

## The training loop

1. Show text and hide the next token.
2. Measure the loss.
3. Nudge every constant slightly so the correct token becomes more likely. The direction of each nudge is called the gradient.
4. Repeat billions of times.

## Everything is this loop with different data

| Stage | Data | What the loss counts |
|---|---|---|
| Pre-training | Huge amounts of general text | Every token |
| Continued pre-training (CPT) | Domain text, e.g. travel rules | Every token (in code: `labels = input_ids`) |
| Supervised fine-tuning (SFT) | `question → answer` examples | Only the answer tokens; the question tokens are masked to `-100` |

Masking the question in SFT means the model learns to produce answers, not to repeat questions. Fine-tuning is the same loop as pre-training, just on a smaller, more specialized dataset.

## Checks
1. During training, what changes: the weights, the context window, or the prompt?
2. Yes/No: do pre-training and CPT use the same objective (predict the next token)?
3. The loss keeps falling on the training data but rises on data the model has not seen. What is probably going on?
