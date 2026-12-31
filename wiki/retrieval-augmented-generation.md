---
title: "Retrieval-augmented generation (RAG)"
tags: [field/ai, topic/dl]
type: framework
sources: [lewis-2020-rag]
created: 2026-12-24
last_checked: 2026-12-25
memorize: false
---

# ![[assets/pixel/ai.svg|32]] Retrieval-augmented generation (RAG)

Joins a language model's trained knowledge with a searchable store of documents.[^a]

## Method

1. A retriever finds the top documents for the query.[^b]
2. A generator writes the answer conditioned on the query and those documents.[^b]
3. RAG-Sequence uses one document for the whole answer; RAG-Token can use a different one for each token.[^c]

## Why use it

- Knowledge can be updated by replacing the index. With a matching index it answered 70% (2016) and 68% (2018) of world-leader questions; with a mismatched one, 12% or 4%.[^d]
- When writing Jeopardy questions, people judged it more factual than the baseline (BART) in 42.7% of cases, against 7.1% the other way.[^d]
- The store is raw text, so people can read it and edit it.[^e]

## Where it fails

- An out-of-date index gives out-of-date answers, as the mismatched-index test shows.[^d]
- The authors claim it makes things up *less*, not never.[^f]

## Connections

> [!note] Inference
> - Argo Notes works on the same idea: Ask reads your pages and cites them. The quality of `raw/` limits the quality of the answers.
> - Checking where a passage came from is source criticism, as in [[digital-history]].
> - Builds on [[transformer-attention]].

[^a]: [[raw/lewis-2020-rag.pdf#page=1|Lewis et al. 2020, abstract, p.1]]
[^b]: [[raw/lewis-2020-rag.pdf#page=2|Lewis et al. 2020, §1, p.2]]
[^c]: [[raw/lewis-2020-rag.pdf#page=3|Lewis et al. 2020, §2.1, p.3]]
[^d]: [[raw/lewis-2020-rag.pdf#page=8|Lewis et al. 2020, table 4 and index test, p.8]]
[^e]: [[raw/lewis-2020-rag.pdf#page=9|Lewis et al. 2020, related work, p.9]]
[^f]: [[raw/lewis-2020-rag.pdf#page=10|Lewis et al. 2020, Broader Impact, p.10]]
