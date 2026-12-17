# Lesson 4 — Fine-tuning methods
<!-- chapter: 01-how-models-are-trained -->

Fine-tuning is the training loop from Lesson 3, started from an existing model and run on smaller, specialised data. The methods below differ in three things only: **what data** goes in, **what the loss rewards**, and **which weights** are allowed to change.

## First: prompting is not fine-tuning

Few-shot prompting (pasting examples into the prompt) changes the context, not the weights. It is instant and reversible, but costs tokens on every request and only works as long as the examples fit in the window. Fine-tuning changes the weights once; every later request benefits without the examples. Try prompting first. Fine-tune when prompting is too expensive, too long, or not reliable enough.

## Continued pre-training (CPT): add domain knowledge

Same objective as pre-training: predict every next token. The data is raw domain text: manuals, rules, papers, documentation. In code, the labels are simply the input shifted by one, which libraries express as `labels = input_ids`.

Use CPT when the model lacks the vocabulary and background of a domain: it does not know the terms, the abbreviations or how documents in the field are written. CPT does not teach the model to answer questions; it teaches it to read and write the domain.

Risk: the model drifts towards the domain style and forgets general skills. Lesson 5 covers the fixes.

## Supervised fine-tuning (SFT): teach behaviour and format

The data is pairs: a prompt and the answer you want. They are wrapped in the model's **chat template** (special tokens that mark system, user and assistant turns), then the loss is computed **only on the answer tokens**. The prompt tokens get the label `-100`, which the loss function ignores:

```
tokens:  <user> What is 2+2? </user> <assistant> 4 </assistant>
labels:  -100   -100 ... -100        -100        4   </assistant>
```

This is called **completion-only loss** or loss masking. Without it, the model also learns to write questions, which wastes capacity and can make it ramble.

SFT is how a base model becomes an assistant, and how you teach a specific output format: always answer in JSON, always cite a rule number, refuse certain requests. A few thousand high-quality examples often beat a hundred thousand sloppy ones.

## Full-parameter vs LoRA

**Full-parameter** fine-tuning updates every weight. It is the most expressive, but memory-hungry: with AdamW in mixed precision you need roughly 16 bytes per parameter (weights, gradients, optimizer state), so a 7B model needs about 112 GB before counting activations.

**LoRA** (low-rank adaptation) freezes the original weights and learns a small correction next to selected matrices. For a weight matrix W of size d × k, LoRA adds two thin matrices: B (d × r) and A (r × k), where the **rank** r is small, like 8 to 64:

```
output = W·x + (alpha / r) · B·A·x
```

| | Full fine-tune | LoRA, r = 16 |
|---|---|---|
| Trainable numbers for one 4096 × 4096 matrix | 16,777,216 | 16 × (4096 + 4096) = 131,072 |
| Share of that matrix | 100% | about 0.8% |
| Typical learning rate | 1e-5 to 2e-5 | 1e-4 to 2e-4 |
| Output | A whole new model | A small **adapter** file (MBs) |

Words to know:

- **Rank (r):** capacity of the adapter. Higher rank learns more, costs more, and can overfit more.
- **Alpha:** a scale on the adapter's output; the effective strength is alpha / r.
- **Target modules:** which matrices get adapters, usually the attention projections and often the MLP layers too.
- **Adapter:** the trained A and B matrices, saved separately. You can keep one base model and swap adapters per task.
- **Merge:** compute W + (alpha / r)·B·A once and save the result as an ordinary model. Merging is needed before exporting to formats that do not support adapters.
- **QLoRA:** LoRA on top of a base model loaded in 4-bit, so a 7B fine-tune fits on one consumer GPU.

Because LoRA can only make a low-rank change, it also forgets less of what the model knew, which is part of why it tolerates a higher learning rate.

## DPO: learn from "this one, not that one"

Some qualities are easier to judge than to write: tone, helpfulness, not inventing facts. **DPO** (direct preference optimisation) trains on triples: a prompt, a **chosen** answer and a **rejected** answer. The loss raises the probability of the chosen answer relative to the rejected one, measured against a frozen copy of the starting model (the **reference model**) so the model does not drift too far. A setting called beta controls how far it may move.

DPO usually comes after SFT. A typical source of pairs: generate two answers, have a person or a stronger model pick the better one.

## RLHF and RLVR: learn from a reward

Reinforcement learning lets the model try, get scored, and shift towards what scored well.

- **RLHF** (from human feedback): people rank answers, a separate **reward model** learns to predict their preferences, and the model is trained (classically with an algorithm called PPO) to maximise that predicted reward. Powerful, but the reward model can be fooled.
- **RLVR** (with verifiable rewards): the reward comes from a check that cannot be argued with. Did the code pass the unit tests? Does the maths answer equal the known result? Does the JSON validate against the schema? Think of it as CI for model outputs.

**GRPO** is a popular algorithm for RLVR. For each prompt it samples a group of answers, say 8, scores each one, and pushes up the answers that beat the group's average and down the ones below it. Comparing within the group removes the need for a separate value model, which makes it cheaper than PPO.

## Distillation and synthetic data

A large **teacher** model can write training data for a small **student** model. Two flavours:

- **Synthetic data:** the teacher writes questions and answers (or rewrites documents) and the student is trained on that text with SFT or CPT. Cheap and scalable, but the teacher's mistakes become the student's facts, so you validate the data (Lesson 5).
- **Logit distillation:** the student learns to match the teacher's full probability distribution, not just the chosen token. It carries more information per example but needs both models to share a tokenizer.

Check the teacher's licence: some providers' terms forbid using their outputs to train competing models.

## RAG or fine-tuning?

| Need | Better fit | Why |
|---|---|---|
| Facts that change (prices, policies, stock) | RAG | Update the documents, not the weights; you can cite the source |
| Large private document sets | RAG | Weights store facts unreliably; retrieval is exact |
| A fixed output format or style | Fine-tuning | Behaviour is what weights learn best |
| Domain vocabulary and reasoning patterns | CPT, then SFT | The model needs to read the domain fluently |
| Lower cost or latency per request | Fine-tuning | Removes long instructions and examples from every prompt |

They combine well: fine-tune for format and domain fluency, retrieve for current facts.

## Checks
1. In SFT, the prompt tokens get the label -100. What does that do, and what would go wrong without it?
2. A team wants their model to know the terminology of maritime law, which it currently fumbles. Would you start with CPT or SFT, and why?
3. For a 4096 × 4096 matrix, how many trainable numbers does LoRA with rank 8 add? Show the calculation.
4. You have pairs of answers where reviewers marked one as better. Which method fits this data, and what is the reference model for?
5. Give one example of a verifiable reward for RLVR, and say why it is harder to game than a learned reward model.
6. Store opening hours change every week. Fine-tune them in or use RAG? One line why.
