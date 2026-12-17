# Lesson 8 — Capstone: a fine-tuning case study
<!-- chapter: 01-how-models-are-trained -->

This lesson ties Lessons 2 to 7 into one project. The case is fictional and simplified, but every step is a real technique. Your job in the checks is to explain it back in your own words. Once you can, you can read a real model-training write-up and follow it.

## The project

**Pantry** is a cooking assistant that runs fully offline on a laptop. It answers questions such as "Is this recipe nut-free?", "Scale this to 6 people" and "How much protein per serving?". Requirements: correct numbers, answers in a fixed JSON format the app renders, and no internet.

Starting point: an open 3B base model. Ground truth: a nutrition database and a recipe database the company owns.

## Stage 0: the ontology does the facts

A 3B model cannot memorise thousands of nutrition values reliably, and should not have to. The team defines a **domain ontology**: a typed schema of the things in the domain and how they relate.

| Type | Fields | Relations |
|---|---|---|
| Ingredient | name, unit, nutrients per 100 g | contains Allergen |
| Recipe | title, servings, steps | uses Ingredient (with quantity) |
| Allergen | name | appears in Ingredient |

The model's job is language: understand the question, map it onto the ontology (which recipe, which ingredient, which unit), and write the answer. Deterministic code does the facts: look up nutrients, sum quantities, convert units. The model emits a structured request; the app computes; the model phrases the result.

This split is the key design idea. The small model handles what models are good at; the typed schema and code handle what must be exact.

## Stage 1: synthetic data from ground truth

People cannot write 50,000 examples by hand. The pipeline:

1. **Ground truth:** sample real records from the databases.
2. **Teacher model:** a large model writes questions and answers about each record in many phrasings, including typos, vague questions and out-of-scope requests.
3. **Validator (the linter):** code checks every example: the JSON validates against the schema, every ingredient exists in the database, every number matches what the code computes, allergen claims match the relations. Failures are dropped and counted.
4. **Split by source:** recipes are assigned to train, validation or test before generation, so no recipe appears in two splits.

Each example records its source record, teacher prompt version and validator result (provenance).

## Stage 2: CPT, then SFT

**CPT** on cookbook-style text and the company's recipe and nutrition documentation teaches the model the domain's vocabulary: "blanch", "fold", "mg per serving". Next-token loss on every token, a modest learning rate, about one epoch.

**SFT** on the validated question → JSON answer pairs teaches the behaviour and the format, with completion-only loss. It uses LoRA at a low learning rate, and the mix includes about 15% **replay** data (general instruction examples) so the model keeps its general skills.

Why this order matters: CPT first gives SFT a model that already reads the domain fluently, so SFT can focus on behaviour. Doing SFT first and CPT after would wash out the format, because CPT trains on plain text with no chat template. Why these settings: a low learning rate, LoRA and replay all reduce forgetting; few epochs reduce overfitting.

## Stage 3: evaluation drives the next round

The team ran the suite on the base model first (the baseline), then on the candidate:

| Gate | Base | Round 1 | Round 2 |
|---|---|---|---|
| Recipe questions, exact match | 0.31 | 0.84 | 0.88 |
| Unit conversions correct | 0.55 | 0.62 | 0.93 |
| JSON valid (with grammar) | 1.00 | 1.00 | 1.00 |
| General benchmark change vs base | 0 | −4 | −1.5 |

Round 1 failed two gates: unit conversions were weak, and general skills dropped by more than the 2-point limit. Each failure became a change:

- **Conversions:** the team added targeted conversion examples and a small RLVR stage with GRPO. The reward is 1 if the computed conversion equals the code's answer, else 0: verifiable, impossible to argue with.
- **Forgetting:** replay was raised from 15% to 20% and SFT ran for one epoch instead of two.

Round 2 passed every gate. This loop (eval failure → diagnosis → targeted data or a setting change → retrain → re-eval) is what most real training work looks like.

## Stage 4: export, quantize, sign, release

1. **Merge** the LoRA adapter into the base weights.
2. **Convert** the merged model to GGUF and **quantize** it to Q5_K_M: about 2.1 GB, which fits comfortably on a laptop.
3. **Re-run the gates on the quantized file**, because that is what ships.
4. **Sign** the file: compute its hash and sign it with the company's private key (for example with Ed25519). The app verifies the signature with the public key before loading, so a tampered or corrupted model file is refused.
5. **Release** only if every gate passes, like a CI pipeline promoting a build.

At runtime, the app loads the GGUF with llama.cpp, applies a GBNF grammar so outputs always parse, runs the structured request against the databases, and shows the answer.

## Checks
1. Describe in your own words how Round 1's eval failures turned into changes for Round 2. Why is RLVR a good fit for unit conversions?
2. Walk through the synthetic-data pipeline from ground truth to training set. Where would a teacher hallucination be caught?
3. Why does CPT come before SFT here, and which three settings protect against forgetting?
4. List the export steps in order and say why the gates run again after quantization and what signing protects against.
5. Why does Pantry use an ontology plus code for nutrition facts instead of training the facts into the model?
