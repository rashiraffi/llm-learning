# Lesson 5 — Failure modes and data quality
<!-- chapter: 01-how-models-are-trained -->

Most fine-tuning failures are not bugs in the training code. They are problems with the data or with how the run was judged. This lesson covers the five that come up again and again.

## Overfitting: memorising instead of learning

A model overfits when it learns the training examples themselves rather than the pattern behind them. The signature is in two loss curves:

```
step:              100    200    300    400    500
training loss:     1.60   1.20   0.90   0.55   0.30   ← keeps falling
validation loss:   1.65   1.35   1.25   1.30   1.45   ← turns back up after ~300
```

Validation loss is the loss on examples the model never trains on. When it turns upward while training loss keeps falling, the model has started memorising. The best checkpoint is around step 300.

Fixes, roughly in the order to try them:

- Stop earlier: keep the checkpoint with the lowest validation loss (**early stopping**).
- Fewer epochs: 1 to 2 is often enough for fine-tuning.
- More and more varied data: paraphrases, different phrasings of the same question.
- Lower capacity: a smaller LoRA rank, or a lower learning rate.

A tell-tale sign in outputs: the model answers new questions with fragments of training answers, word for word.

## Catastrophic forgetting and replay

Train hard on narrow data and the model loses skills it had: it starts answering everything in domain jargon, forgets how to write code, or breaks its chat format. Nothing in the loss stops this, because the loss only measures the new data.

Fixes:

- **Replay:** mix some general data into the training set (often 5% to 20%), such as general instruction examples or text like the original pre-training data. The model keeps practising old skills while learning new ones.
- **A low learning rate** and few epochs, so weights move less.
- **LoRA** instead of full fine-tuning: a low-rank change is a smaller change.
- **Measure it:** run a general benchmark before and after (Lesson 7). Forgetting you do not measure is forgetting you ship.

## Train, validation, test, and leakage

Split the data before training:

| Split | Typical share | Used for | Rule |
|---|---|---|---|
| Train | 80% – 90% | Updating the weights | The model sees it every epoch |
| Validation | 5% – 10% | Picking checkpoints and settings | Look often; never train on it |
| Test (holdout) | 5% – 10% | The final, honest score | Look once, at the end |

**Leakage** means test information slipped into training, so scores look better than reality. Common ways it happens:

- **Duplicates:** the same or nearly the same example appears in both train and test. Deduplicate before splitting, using exact hashes and fuzzy matching such as n-gram overlap.
- **Templates:** synthetic examples generated from one template land in both splits. The model learns the template, not the skill. Split by template or by source document, not by row.
- **Benchmark contamination:** public test sets are on the web, so they may be in pre-training data already. Prefer private eval sets.
- **Tuning on test:** if you keep changing settings until the test score goes up, the test set has quietly become a validation set.

## Teacher hallucinations and deterministic linters

Synthetic data inherits the teacher's mistakes. A teacher asked to write 10,000 questions and answers will invent a plausible number, a wrong rule reference or a malformed record in some of them, confidently. The student learns those as facts.

The defence is **deterministic validation**: code, not another model, that checks each generated example against ground truth before it enters the training set. Think of it as a linter for training data:

- Does the JSON parse and match the schema?
- Does every ID, code or name exist in the reference database?
- Do the numbers match what the source system computes?
- Do required fields appear, and are forbidden phrases absent?

Drop or repair whatever fails, and track the rejection rate per teacher prompt. A high rate means the prompt needs fixing. A model judging another model's output can catch style problems, but it shares the same blind spots, so use it as a second layer, not the gate.

## Data licensing and provenance

Every example in a training set should be traceable to a source you are allowed to use. Problems to screen for:

- **Licences:** a dataset under CC-BY-NC forbids commercial use; some licences require attribution; some code licences have share-alike terms.
- **Model terms of service:** some API providers forbid using their outputs to train competing models, which matters for synthetic data.
- **Copyright:** scraped books, paywalled articles and proprietary manuals are risky.
- **Personal data:** names, emails and IDs in support logs fall under privacy law and should be removed or anonymised.

Keep a **provenance record** per example or per batch: source, licence, date, how it was generated or transformed. When someone asks "where did the model learn this?", that record is the answer, and it lets you delete a banned source and retrain.

## Checks
1. Training loss keeps falling, validation loss rose for the last three evaluations. Name the problem and two things you would change.
2. After a domain fine-tune, the model writes everything in domain jargon and can no longer write a simple Python function. What happened, and what is replay?
3. You generated 5,000 examples from 50 templates and split them randomly by row. Why might your test score be too optimistic, and how would you split instead?
4. Why is "ask another LLM if the data looks right" a weak gate for synthetic data? What would you use instead?
5. A great dataset is licensed CC-BY-NC. Can you use it to train a model you sell? What record should you keep for every source?
