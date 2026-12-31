---
title: "Target trial emulation"
tags: [field/medicine, topic/evidence]
type: framework
sources: [target-2023-protocol]
evidence_level: not applicable (method page)
guideline: none
guideline_version: none
created: 2026-12-24
last_checked: 2026-12-25
memorize: false
---

# ![[assets/pixel/medicine.svg|32]] Target trial emulation

Plans an observational study as if it were a randomised trial.[^a]

## Method

1. Specify the trial you would ideally run.[^a]
2. Emulate it with observational data.[^a]

> [!note] Inference
> In practice this means writing down who is eligible, the treatments compared, when follow-up starts, the outcome and the analysis before touching the data.

## Why use it

- For questions where a trial is not feasible, ethical or timely.[^a]
- It avoids design errors such as selection bias and immortal time bias.[^a]

## Where it fails

- Causal claims from observational data are hard because of confounding.[^a]
- Inference: the framework fixes the design, but it cannot adjust for a confounder nobody measured.

## Reporting

The TARGET project set out to define the minimum items such studies should report.[^b]

Inference: this page rests on the 2023 protocol, so a finished guideline may exist that is not in `raw/`.

## Connections

> [!note] Inference
> - [[mendelian-randomisation]] attacks the same confounding problem from another side. Agreement between them is stronger than either alone.
> - Compare with a real randomised design in [[adaptive-platform-trials]].

[^a]: [[text/target-2023-protocol#Introduction|TARGET 2023, "Introduction"]]
[^b]: [[text/target-2023-protocol#Objective|TARGET 2023, "Objective"]]
