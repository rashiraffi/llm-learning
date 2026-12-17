# Chapter 1 — How Models Are Trained
<!-- weight: 100 -->

<!-- progress:start -->
**Chapter progress: 9.6 / 100 pts** `█░░░░░░░░░`

**Next up:** 1. Text → numbers › Tokenizer: text → token IDs (word pieces, not whole words)
<!-- progress:end -->

Goal: understand how a general base model becomes a domain-specific on-device model (continued pre-training, fine-tuning, quantization, release gates) well enough to explain it back.
Tick rule: a subtopic is ticked when you have shown you understand it (answered a check or explained it back), not when it was only explained to you.
Weights are relative: only the ratios matter.

## 1. Text → numbers [w=10]
> **Progress:** 2.0 / 10.0 pts (20%) · 1/5 subtopics
- [ ] Tokenizer: text → token IDs (word pieces, not whole words) [w=2]
- [ ] Embeddings: token ID → vector (the step merged with tokenizing in quiz Q3) [w=3]
- [x] Next-token prediction: generate = predict one token, append, repeat [w=2] — done 2026-12-17
- [ ] Output is a probability for every token; sampling and temperature [w=1]
- [ ] Context window is not knowledge: the window is what is visible, knowledge lives in the weights [w=2]

## 2. The training loop [w=15]
> **Progress:** 4.0 / 15.0 pts (27%) · 2/6 subtopics
- [x] Inference vs training: weights are frozen while you chat [w=2] — done 2026-12-17
- [x] Parameters are the learned numbers; what "1.7B" counts [w=2] — done 2026-12-17
- [ ] Loss: a number for how wrong the prediction was [w=3]
- [ ] Gradient descent and learning rate: nudge weights to lower the loss [w=3]
- [ ] Epochs and batches: passes over the data [w=2]
- [ ] Pre-training: the same loop at huge scale on general text [w=3]

## 3. Fine-tuning methods [w=25]
> **Progress:** 1.6 / 25.0 pts (6%) · 1/9 subtopics
- [x] Few-shot prompting is not fine-tuning (context vs weights) [w=2] — done 2026-12-17
- [ ] Fine-tuning is the same loop on smaller, specialized data [w=3]
- [ ] CPT (continued pre-training): next-token loss on domain text adds knowledge [w=4]
- [ ] SFT (supervised fine-tuning): prompt → answer pairs, completion-only loss masking [w=5]
- [ ] Full-parameter vs LoRA: rank, adapter, merge [w=5]
- [ ] DPO: learn from chosen vs rejected answers [w=3]
- [ ] RLHF and RLVR (GRPO): reward signals; verifiable rewards are like unit tests [w=3]
- [ ] Distillation and synthetic data: a teacher model writes the training data [w=3]
- [ ] RAG vs fine-tuning: facts that change vs behavior and format [w=3]

## 4. Failure modes and data quality [w=15]
> **Progress:** 0.0 / 15.0 pts (0%) · 0/5 subtopics
- [ ] Overfitting: great on training data, bad on unseen data [w=3]
- [ ] Catastrophic forgetting and replay data [w=4]
- [ ] Train / validation / holdout splits; data leakage [w=3]
- [ ] Teacher hallucinations and deterministic linters [w=2]
- [ ] Data licensing and provenance: why some sources are banned [w=3]

## 5. Making it run on a laptop [w=10]
> **Progress:** 2.0 / 10.0 pts (20%) · 1/5 subtopics
- [ ] Memory math: parameters × bytes per weight [w=3]
- [x] Quantization: fewer bits per weight, less memory [w=2] — done 2026-12-17
- [ ] Quantization formats and GGUF (Q5_K_M, llama.cpp) [w=2]
- [ ] Constrained decoding: a grammar (GBNF) forces valid JSON [w=2]
- [ ] Mixture of experts: "26B A4B" means 26B total, 4B active per token [w=1]

## 6. Evaluation [w=10]
> **Progress:** 0.0 / 10.0 pts (0%) · 0/5 subtopics
- [ ] Perplexity: how surprised the model is by text [w=2]
- [ ] Task metrics: exact match and F1 [w=2]
- [ ] Closed-book vs open-book evals (without vs with reference material in the prompt) [w=2]
- [ ] Benchmark before training; release gates work like CI [w=3]
- [ ] Internal eval can lie: a model can ace its own eval and still fail in production [w=1]

## 7. Capstone: explain a real fine-tuning case study [w=15]
> **Progress:** 0.0 / 15.0 pts (0%) · 0/5 subtopics
- [ ] Explain how evaluation failures drive each new training round, in your own words [w=4]
- [ ] Explain a synthetic-data pipeline: ground truth → teacher model → validator [w=3]
- [ ] Explain the CPT → SFT stages and why the order and settings matter [w=4]
- [ ] Explain export, quantization, signing and release gates [w=2]
- [ ] Explain how a domain ontology (typed schema) complements a small model [w=2]

## Open checks
- Lesson 1 Q1: during training, what changes: the weights, the context window, or the prompt?
- Lesson 1 Q2: yes/no: do pre-training and CPT use the same objective (predict the next token)?
- Lesson 1 Q3: loss keeps falling on training data but rises on unseen data. What is probably happening?
