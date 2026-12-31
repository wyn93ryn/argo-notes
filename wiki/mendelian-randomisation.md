---
title: "Mendelian randomisation"
tags: [field/medicine, topic/evidence]
type: framework
sources: [davies-2018-mendelian-randomisation]
evidence_level: not applicable (method page)
guideline: none
guideline_version: none
created: 2026-12-24
last_checked: 2026-12-24
memorize: false
---

# ![[assets/pixel/medicine.svg|32]] Mendelian randomisation

Uses genetic variants as natural stand-ins for a risk factor, to reduce unmeasured confounding.[^a]

## Three assumptions

| Name[^b] | Meaning |
|---|---|
| Relevance | the variant is linked to the risk factor |
| Independence | the variant and the outcome share no common cause |
| Exclusion restriction | the variant affects the outcome only through the risk factor |

## Example

For C-reactive protein and coronary heart disease, the genetic evidence suggests that targeting CRP is unlikely to prevent disease.[^c]

## Where it fails

- **Pleiotropy:** a variant that acts through another route biases the result. MR-Egger and median estimators help to test for this.[^d]
- **Weak instruments:** variants with small effects in small samples give low power and can be biased.[^e]
- **Timing:** variants reflect lifelong differences, not the effect of a treatment started at a given age.[^f]
- Guidelines should not be rewritten on this evidence alone.[^g]

## Connections

> [!note] Inference
> - Complements [[target-trial-emulation]]: different assumptions, same question.
> - A lifelong difference in blood pressure is not the same as treating it late, which matters when reading [[hypertension-diagnosis-and-targets]].

[^a]: [[text/davies-2018-mendelian-randomisation#A method to overcome confounding|Davies et al. 2018, "A method to overcome confounding"]]
[^b]: [[text/davies-2018-mendelian-randomisation#What assumptions does Mendelian randomisation depend on?|Davies et al. 2018, "What assumptions does Mendelian randomisation depend on?"]]
[^c]: [[text/davies-2018-mendelian-randomisation#Triangulating the evidence|Davies et al. 2018, "Triangulating the evidence"]]
[^d]: [[text/davies-2018-mendelian-randomisation#Genetic pleiotropy|Davies et al. 2018, "Genetic pleiotropy"]]
[^e]: [[text/davies-2018-mendelian-randomisation#Single or multiple genetic variants|Davies et al. 2018, "Single or multiple genetic variants"]]
[^f]: [[text/davies-2018-mendelian-randomisation#Clinical and public health implications|Davies et al. 2018, "Clinical and public health implications"]]
[^g]: [[text/davies-2018-mendelian-randomisation#How should findings from Mendelian randomisation be interpreted?|Davies et al. 2018, "How should findings from Mendelian randomisation be interpreted?"]]
