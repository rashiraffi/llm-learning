# Lesson 6 — Making it run on a laptop
<!-- chapter: 01-how-models-are-trained -->

A trained model is a pile of numbers. Whether it runs on a laptop comes down to how many numbers there are, how many bytes each one takes, and how much of the model has to work for each token.

## Memory math

The first estimate is simple:

```
memory for weights ≈ parameters × bytes per weight
```

| Precision | Bytes per weight | 3B model | 7B model | 70B model |
|---|---|---|---|---|
| FP32 (training master copy) | 4 | 12 GB | 28 GB | 280 GB |
| BF16 / FP16 (normal release) | 2 | 6 GB | 14 GB | 140 GB |
| 8-bit | 1 | 3 GB | 7 GB | 70 GB |
| about 5.5-bit (e.g. Q5_K_M) | ~0.69 | ~2.1 GB | ~4.8 GB | ~48 GB |
| 4-bit (e.g. Q4_K_M) | ~0.6 | ~1.8 GB | ~4.2 GB | ~42 GB |

On top of the weights you need:

- **KV cache:** the saved attention keys and values for every token in the context. It grows linearly with context length; for a 7B model at a few thousand tokens it is typically hundreds of MB, and at 100K+ tokens it can rival the weights.
- **Runtime overhead:** buffers and activations, usually under a GB.

Laptop rule of thumb: a 7B model at 4-bit needs about 5 to 6 GB of free memory; a 3B model at 5-bit fits in about 3 GB. Training needs far more than inference: roughly 16 bytes per parameter for full fine-tuning (Lesson 4).

## Quantization: fewer bits per weight

Quantization stores each weight with fewer bits. The common approach works in **blocks**: take, say, 32 weights, store one scale factor for the block, and store each weight as a small integer:

```
original:    0.12  −0.03   0.07  ...   (16 bits each)
scale:       0.008                     (one per block)
stored:      15    −4      9     ...   (4 bits each)
restored:    0.120 −0.032  0.072 ...   ≈ original
```

The error per weight is small, and models turn out to be robust to it. Rough quality picture: 8-bit is nearly indistinguishable from the original; 5- and 6-bit lose very little; 4-bit is the usual sweet spot; 3-bit and below degrade noticeably, more so for small models.

Quantize after training, from the final merged model. Always run your eval set on the quantized file, not only on the original: the file you ship is the model you ship.

## GGUF and llama.cpp

**llama.cpp** is an open-source C/C++ inference engine that runs models on CPUs, Apple Silicon and consumer GPUs. **GGUF** is its file format: one file that holds the quantized weights, the tokenizer and the metadata (architecture, context length, chat template). Tools like Ollama and LM Studio build on the same engine and format.

The quantization names encode the recipe:

| Name | Meaning |
|---|---|
| Q8_0 | 8-bit, simple block scheme |
| Q4_0 | 4-bit, simple block scheme (older) |
| Q4_K_M | 4-bit **k-quant**, **medium** mix |
| Q5_K_M | 5-bit k-quant, medium mix; about 5.5 to 5.7 bits per weight on average |
| Q6_K | 6-bit k-quant |

**K-quants** group blocks into super-blocks with their own scales, which is more accurate per bit. The **S / M / L** suffix says how many sensitive tensors (for example parts of attention and the output layer) are kept at higher precision: M is the common default.

A typical export path after fine-tuning: merge the LoRA adapter into the base, convert the merged model to GGUF in 16-bit, then quantize that file to the target format.

## Constrained decoding: guaranteed valid output

Small models make format slips: a missing brace, an unquoted key. **Constrained decoding** removes the possibility. At every step, before sampling, the runtime masks out every token that would break a grammar, so the model can only pick tokens that keep the output valid.

llama.cpp expresses grammars in **GBNF**. A tiny example that only allows `{"answer": "..."}`:

```
root   ::= "{" ws "\"answer\":" ws string ws "}"
string ::= "\"" [^"]* "\""
ws     ::= [ \t\n]*
```

Most runtimes can also convert a JSON Schema into a grammar for you. Two caveats: the grammar guarantees the **shape**, not the **truth** of the content, and a grammar that fights what the model wants to say can push it into odd tokens. Fine-tune for the format and constrain as a safety net.

## Mixture of experts: total vs active parameters

In a **mixture-of-experts (MoE)** model, some layers contain many parallel sub-networks called **experts**. A small **router** picks a few experts per token, for example 8 out of 128, and only those run.

Names show both numbers. A public example is Qwen3-30B-A3B: about 30B total parameters, about 3B **active** per token.

| | Dense 30B | MoE 30B total, 3B active |
|---|---|---|
| Memory to load | All 30B | All 30B (any expert may be picked) |
| Compute per token | 30B worth | About 3B worth |
| Speed | Slow on a laptop | Close to a 3B dense model |

So MoE saves compute, not memory: you still need room for every expert, but each token is cheap. Quantization handles the memory side.

## Checks
1. Estimate the memory for the weights of a 4B model at BF16 and at 4-bit. Show the calculation.
2. Besides the weights, what grows when you use a longer context, and why?
3. What do the parts of "Q5_K_M" tell you?
4. Your model sometimes emits invalid JSON. What does constrained decoding guarantee, and what does it not guarantee?
5. A model is named "26B A4B". How much memory does it need compared to a dense 4B model, and how fast is it per token? One line each.
6. Why should the release eval run on the quantized file rather than the original BF16 model?
