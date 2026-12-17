# Lesson 3 — The training loop
<!-- chapter: 01-how-models-are-trained -->

Lesson 1 gave the loop in four lines. This lesson opens each line up: what the loss actually is, how the nudge is computed, how data is fed in, and what changes when the same loop runs at enormous scale.

## Parameters, briefly

A "1.7B" model has 1.7 billion parameters: the learned numbers in its embedding table, attention layers and other layers. They are stored as a list of matrices. Training changes them; using the model (inference) does not. Every chat you have runs on frozen weights.

## Loss: one number for "how wrong"

For next-token prediction the loss is **cross-entropy**: minus the log of the probability the model gave to the correct token.

```
loss = −log(p_correct)
```

| Probability given to the correct token | Loss |
|---|---|
| 0.99 | 0.01 |
| 0.90 | 0.11 |
| 0.40 | 0.92 |
| 0.10 | 2.30 |
| 0.01 | 4.61 |

Two things to notice:

- Confident and right costs almost nothing. Confident and wrong costs a lot. This pushes the model to be calibrated.
- A training example is many predictions at once. A 1,000-token passage gives 1,000 next-token predictions, and the loss is their average.

Typical numbers: a large pre-trained model sits around 1.5 to 2.5 on general text. A fine-tuning run starting at 1.8 and settling at 1.2 is normal. The absolute value means less than the trend, and you only compare losses measured with the same tokenizer.

## Gradient descent: which way to nudge

Picture the loss as a landscape over billions of dimensions, one per parameter. You want to walk downhill. The **gradient** is, for every parameter, how much the loss would change if that parameter moved a tiny bit. Then:

```
new_weight = weight − learning_rate × gradient
```

**Backpropagation** is the algorithm that computes the gradient for every parameter in one backward pass through the network. It costs about twice as much as the forward pass, so one training step costs roughly three forward passes.

The **learning rate** is the step size, and it is the most important setting:

| Learning rate | What happens |
|---|---|
| Too high | The loss jumps around or explodes; in fine-tuning, the model forgets what it knew |
| About right | The loss falls steadily, then flattens |
| Too low | The loss barely moves; you pay for compute and learn little |

Typical values: pre-training around 3e-4; full fine-tuning around 1e-5 to 2e-5; LoRA fine-tuning around 1e-4 to 2e-4 (Lesson 4 explains why LoRA tolerates more). Runs usually **warm up** (start small and ramp up over the first few hundred steps) and then **decay** the rate towards zero.

In practice nobody uses plain gradient descent. The **AdamW** optimizer keeps two running averages per parameter (momentum and scale) and adapts each parameter's step. That is better, but it costs memory: two extra numbers per parameter.

## Batches, steps and epochs

You do not compute the gradient over the whole dataset at once. You take a **batch** (for example 32 examples), compute the average loss and gradient over it, and update. That is one **step**. One **epoch** is one full pass over the training data.

```
steps per epoch = examples / batch size
10,000 examples / batch 32 ≈ 313 steps per epoch
3 epochs ≈ 940 steps
```

- Bigger batches give smoother, more reliable gradients but need more memory. **Gradient accumulation** fakes a big batch by adding up the gradients of several small ones before updating.
- Pre-training rarely does more than about 1 epoch: there is so much data that seeing it once is enough.
- Fine-tuning typically does 1 to 3 epochs. More passes over a small dataset leads to memorising it (Lesson 5).

## Pre-training: the same loop, enormous scale

Pre-training is this exact loop with random starting weights and general text: web pages, books, code, papers. Public reports describe 2 to 15+ trillion tokens for modern open models, thousands of GPUs, and weeks to months of compute. The output is a **base model**: very good at continuing text, not yet good at following instructions or chatting.

Everything after that is post-training: the same loop, plus a few variants, on much smaller curated data.

| Stage | Starting weights | Data | Scale |
|---|---|---|---|
| Pre-training | Random | General text | Trillions of tokens |
| Continued pre-training | A base model | Domain text | Millions to billions of tokens |
| Supervised fine-tuning | A base or CPT model | Prompt → answer examples | Thousands to millions of examples |
| Preference / RL training | An SFT model | Rankings or rewards | Thousands to hundreds of thousands of prompts |

## The whole loop in code

A minimal training step in PyTorch-style pseudocode:

```
for batch in data_loader:                 # one step per batch
    logits = model(batch.input_ids)       # forward pass
    loss = cross_entropy(logits, batch.labels)
    loss.backward()                       # backprop: fills .grad on every parameter
    optimizer.step()                      # AdamW: weight -= lr * adjusted gradient
    optimizer.zero_grad()
    scheduler.step()                      # warmup / decay the learning rate
```

Libraries such as Hugging Face Transformers, TRL and Axolotl wrap this loop, but every training job you will read about is this loop underneath.

## Checks
1. The model gives the correct next token a probability of 0.9 in one case and 0.01 in another. Which case has the higher loss, and roughly by how much?
2. You set the learning rate 10× too high for a fine-tune. What would you expect to see in the loss curve, and what could happen to the model's general skills?
3. You have 20,000 examples, batch size 16, and train for 2 epochs. About how many optimizer steps is that?
4. Why does pre-training usually see its data about once, while fine-tuning often does 2 or 3 epochs?
5. Yes/No: is "pre-training" a different algorithm from fine-tuning? Explain in one line.
