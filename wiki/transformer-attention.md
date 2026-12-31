---
title: "Transformers and attention"
tags: [field/ai, topic/dl]
type: concept
sources: [vaswani-2017-attention]
created: 2026-12-24
last_checked: 2026-12-24
memorize: false
---

# ![[assets/pixel/ai.svg|32]] Transformers and attention

A network built only on attention, without recurrence or convolution.[^a]

## Method

Each output is a weighted sum of values; the weights come from comparing a query with keys.[^b]

$$\mathrm{Attention}(Q,K,V) = \mathrm{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right)V$$

| Symbol | Meaning[^c] |
|---|---|
| $Q, K, V$ | matrices of queries, keys and values |
| $d_k$ | dimension of the queries and keys |

- **Scaling:** large $d_k$ is suspected to push softmax into regions with very small gradients, so scores are divided by $\sqrt{d_k}$.[^c]
- **Multi-head:** several attention layers run in parallel on different learned projections; the paper uses 8.[^d]
- **Masking:** the decoder blocks attention to later positions, so a prediction depends only on earlier outputs.[^b]

```python
from math import exp, sqrt
q, keys, values = [1, 0], [[1, 0], [0, 1]], [10, 20]
scores = [sum(a * b for a, b in zip(q, k)) / sqrt(len(q)) for k in keys]
weights = [exp(s) / sum(map(exp, scores)) for s in scores]
print([round(w, 3) for w in weights], round(sum(w * v for w, v in zip(weights, values)), 2))
```

Output:

```
[0.67, 0.33] 13.3
```

## Why it mattered

It trained with far more parallelism than recurrent models, which must process positions in order.[^e]

> [!warning] Two figures in one paper
> The English-to-French score is 41.8 in the abstract[^a] and table 2, but 41.0 in the text on the same page as the table.[^f]

## Limits

- The authors list handling large inputs efficiently, for example with local or restricted attention, as future work.[^g]

## Connections

> [!note] Inference
> - Base architecture for [[retrieval-augmented-generation]], [[preference-tuning]] and [[ai-agents-and-robot-learning]].

[^a]: [[raw/vaswani-2017-attention.pdf#page=1|Vaswani et al. 2017, abstract, p.1]]
[^b]: [[raw/vaswani-2017-attention.pdf#page=3|Vaswani et al. 2017, §3.1–3.2, p.3]]
[^c]: [[raw/vaswani-2017-attention.pdf#page=4|Vaswani et al. 2017, §3.2.1, p.4]]
[^d]: [[raw/vaswani-2017-attention.pdf#page=5|Vaswani et al. 2017, §3.2.2, p.5]]
[^e]: [[raw/vaswani-2017-attention.pdf#page=2|Vaswani et al. 2017, §1, p.2]]
[^f]: [[raw/vaswani-2017-attention.pdf#page=8|Vaswani et al. 2017, §6.1 and table 2, p.8]]
[^g]: [[raw/vaswani-2017-attention.pdf#page=10|Vaswani et al. 2017, §7, p.10]]
