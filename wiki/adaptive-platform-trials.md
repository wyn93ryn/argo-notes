---
title: "Adaptive platform trials"
tags: [field/medicine, topic/evidence]
type: framework
sources: [bofill-roig-2022-platform-controls, recovery-2021-dexamethasone]
evidence_level: not applicable (method page)
guideline: none
guideline_version: none
created: 2026-12-24
last_checked: 2026-12-25
memorize: false
---

# ![[assets/pixel/medicine.svg|32]] Adaptive platform trials

Tests several treatments in one ongoing trial; new arms can join after it has started.[^a]

## Method

- A shared control group makes this more efficient than separate trials.[^a]
- Arms can be stopped while others continue.[^b]

## Example: RECOVERY

- Patients were in hospital with clinically suspected or laboratory-confirmed Covid-19.[^b]
- Ran at 176 UK health service organisations. Dexamethasone, hydroxychloroquine and lopinavir–ritonavir arms had stopped while others were still recruiting.[^b]
- Dexamethasone 6 mg once daily for up to 10 days was compared with usual care.[^c] ⚠️ verify
- Deaths within 28 days: 22.9% against 25.7% (rate ratio 0.83, 95% CI 0.75 to 0.93).[^d] ⚠️ verify

| Support at entry | Dexamethasone | Usual care | Rate ratio (95% CI)[^d] |
|---|---|---|---|
| Ventilated | 29.3% | 41.4% | 0.64 (0.51 to 0.81) |
| Oxygen only | 23.3% | 26.2% | 0.82 (0.72 to 0.94) |
| None | 17.8% | 14.0% | 1.19 (0.91 to 1.55) |

Without respiratory support there was no evidence of benefit, and harm was possible.[^e] The figures come from a preliminary report.[^e]

## Where it fails

- Control patients recruited before an arm joined ("non-concurrent controls") can bias its result if outcomes drift over time.[^a]
- They can also inflate false positives.[^f]
- Regulatory guidance on using them was still limited in 2022.[^a]

## Connections

> [!note] Inference
> - A platform trial learns in cycles, like [[pdsa-cycle]], but with randomisation and fixed rules.
> - When no trial is possible, consider [[target-trial-emulation]].
> - Rate the result with [[grade-evidence]].

[^a]: [[raw/bofill-roig-2022-platform-controls.pdf#page=1|Bofill Roig et al. 2022, abstract, p.1]]
[^b]: [[text/recovery-2021-dexamethasone#Trial Design and Oversight|RECOVERY 2021, "Trial Design and Oversight"]]
[^c]: [[text/recovery-2021-dexamethasone#Randomization|RECOVERY 2021, "Randomization"]]
[^d]: [[text/recovery-2021-dexamethasone#Primary Outcome|RECOVERY 2021, "Primary Outcome"]]
[^e]: [[text/recovery-2021-dexamethasone#Discussion|RECOVERY 2021, "Discussion"]]
[^f]: [[raw/bofill-roig-2022-platform-controls.pdf#page=2|Bofill Roig et al. 2022, p.2]]
