# Lesson 2 — Text to numbers
<!-- chapter: 01-how-models-are-trained -->

A model only does arithmetic. Before it can read anything, text has to become numbers, and after it has "thought", numbers have to become text again. This lesson walks that path end to end.

## Step 1: the tokenizer turns text into IDs

The tokenizer is a separate program that ships with the model. It splits text into **tokens** and maps each token to an integer ID from a fixed vocabulary, usually 32,000 to 256,000 entries.

Tokens are mostly word pieces, not whole words. Common words get one token; rare words are split into pieces that are common:

```
"The cat sat"     → ["The", " cat", " sat"]          → [791, 8415, 7731]
"unbelievably"    → ["un", "belie", "v", "ably"]     → [359, 33134, 85, 2915]
```

(The exact splits and IDs differ per tokenizer; these are illustrative.)

Why pieces? A vocabulary of whole words would need millions of entries and still fail on typos, names and new words. Pieces cover everything with a small vocabulary. The most common scheme is **BPE** (byte-pair encoding): start from single bytes and repeatedly merge the most frequent neighbouring pair into a new token until the vocabulary is full.

Rules of thumb for English: 1 token is about 4 characters, or about 0.75 words. Code, numbers and non-English text usually cost more tokens per word. This is why prices and context limits are counted in tokens.

Two practical consequences:

- A model and its tokenizer are a pair. Feeding IDs from a different tokenizer gives garbage.
- Models are weak at tasks hidden inside tokens, such as counting letters in a word, because they never see the letters, only the IDs.

## Step 2: the embedding turns IDs into vectors

An ID like 8415 is just a row number. The first layer of the model is a big table, the **embedding matrix**, with one row per vocabulary entry. Each row is a vector, for example 4,096 numbers long. Looking up row 8415 gives the vector for " cat".

| Piece | Who owns it | What it does |
|---|---|---|
| Tokenizer | A separate file shipped with the model | text → integer IDs (no learning during training) |
| Embedding matrix | The first layer of the model | ID → vector of numbers (learned during training) |

The embedding values are parameters: they start random and training adjusts them. After training, tokens used in similar ways end up with similar vectors, so " cat" and " dog" are closer to each other than to " invoice".

The table is big. With 50,000 tokens × 4,096 numbers per row it holds about 205 million parameters on its own.

After the lookup, the vectors flow through the transformer layers. Each layer lets every token look at the earlier tokens (this is called **attention**) and updates its vector. By the last layer, the vector at the final position summarises "everything so far, as it matters for what comes next".

## Step 3: a probability for every token

The last layer's vector is multiplied by an output matrix to give one score per vocabulary entry. These raw scores are called **logits**. A function called **softmax** turns them into probabilities that add up to 1:

```
logits:        Paris 5.1   Lyon 3.0   the 2.2   banana -4.0  ...
probabilities: Paris 0.83  Lyon 0.10  the 0.05  banana 0.0001 ...
```

The model does not output a word. It outputs a full probability distribution over every token in its vocabulary, every single step.

## Step 4: picking one token (sampling)

Something has to choose one token from that distribution:

- **Greedy:** always take the most likely token. Deterministic, but can be repetitive.
- **Sampling:** draw at random according to the probabilities. More varied.
- **Top-p (nucleus):** sample only from the smallest set of tokens whose probabilities add up to p, for example 0.9. This cuts off the long tail of nonsense.

**Temperature** reshapes the distribution before sampling by dividing the logits by T:

| Temperature | Effect | Good for |
|---|---|---|
| 0 | Same as greedy: always the top token | Extraction, JSON, classification |
| 0.2 – 0.7 | Sharper: likely tokens get even likelier | Factual answers with a little variety |
| 1.0 | The model's own distribution, unchanged | Default chat |
| above 1 | Flatter: unlikely tokens get a real chance | Brainstorming; quality drops fast |

Temperature changes how the model picks, not what it knows. A wrong fact at temperature 1 is usually still wrong at temperature 0.

## Step 5: append and repeat

Generation is a loop: pick a token, append it to the input, run the whole model again, pick the next token. A 300-token answer is 300 passes. It stops when the model picks a special end-of-sequence token or hits a length limit. (In practice the model caches the work for earlier tokens, called the **KV cache**, so each new step is cheap.)

## Context window vs knowledge, once more

The **context window** is the maximum number of tokens the model can see in one pass: prompt plus answer so far. It is working memory for this request only. **Knowledge** is whatever training stored in the weights.

- A bigger window lets you paste more text in. It does not add knowledge.
- A new chat starts with an empty window. Nothing from the last chat is visible unless the app pastes it back in.
- Long contexts cost memory (the KV cache grows with every token) and models often use the middle of very long inputs less reliably than the start and end.

## Checks
1. A rare product name is split into four tokens. Name the two steps that turn those four tokens into numbers the transformer layers can work with, and say which one is learned during training.
2. Why do models use word pieces instead of whole words as tokens? Give one reason.
3. You want a model to output a strict JSON object for parsing. Which temperature would you pick, and why?
4. Yes/No: if you raise the temperature, can the model produce a fact it never learned? Explain in one line.
5. A colleague says "this model has a 1M-token context, so it knows more than the 128K one". What is wrong with that?
