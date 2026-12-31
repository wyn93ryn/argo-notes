---
title: "Preference tuning: RLHF and DPO"
tags: [field/ai, topic/dl]
type: framework
sources: [ouyang-2022-instructgpt, rafailov-2023-dpo]
created: 2026-12-24
last_checked: 2026-12-24
memorize: false
---

# ![[assets/pixel/ai.svg|32]] Preference tuning: RLHF and DPO

Trains a language model to give the answers people prefer.[^c]

## Two methods

| | RLHF (InstructGPT, 2022) | DPO (2023) |
|---|---|---|
| Data | demonstrations, then ranked outputs[^a] | pairs of preferred and rejected answers[^d] |
| Reward model | trained separately[^a] | implicit, inside the policy[^e] |
| Final step | reinforcement learning (PPO)[^b] | a classification loss, no sampling during training[^c] |

$$L_{DPO} = -E\left[\log \sigma\left(\beta \log\frac{\pi_\theta(y_w|x)}{\pi_{ref}(y_w|x)} - \beta \log\frac{\pi_\theta(y_l|x)}{\pi_{ref}(y_l|x)}\right)\right]$$

Here $y_w$ is the preferred answer, $y_l$ the rejected one and $\pi_{ref}$ the starting model.[^e]

## Evidence

- People preferred a 1.3B InstructGPT model over the 175B GPT-3.[^b]
- Its made-up content on closed tasks fell from 41% to 21%.[^b]
- DPO's authors report that it matches or beats PPO-based RLHF on summaries and single-turn dialogue.[^c]

## Where it fails

- Tuned models can still invent facts, hedge, or miss a false premise.[^f]
- Toxicity improved a little, bias did not.[^b]
- The model is aligned to particular people: about 40 contractors made the data.[^g] The paper itself asks "who are we aligning to?"[^h]
- How DPO generalises to unfamiliar inputs needs more study.[^i]

## Connections

> [!note] Inference
> - "Whose preferences?" is a question for [[conceptual-engineering]] and [[risk-based-regulation]].
> - A reward is a target, so the side effects in [[okrs]] are worth looking for here.

[^a]: [[raw/ouyang-2022-instructgpt.pdf#page=6|Ouyang et al. 2022, §3.1, p.6]]
[^b]: [[raw/ouyang-2022-instructgpt.pdf#page=3|Ouyang et al. 2022, figure 2 and main findings, p.3]]
[^c]: [[raw/rafailov-2023-dpo.pdf#page=1|Rafailov et al. 2023, abstract, p.1]]
[^d]: [[raw/rafailov-2023-dpo.pdf#page=2|Rafailov et al. 2023, §1, p.2]]
[^e]: [[raw/rafailov-2023-dpo.pdf#page=4|Rafailov et al. 2023, eq. 7, p.4]]
[^f]: [[raw/ouyang-2022-instructgpt.pdf#page=4|Ouyang et al. 2022, §1, p.4]]
[^g]: [[raw/ouyang-2022-instructgpt.pdf#page=7|Ouyang et al. 2022, §3.4, p.7]]
[^h]: [[raw/ouyang-2022-instructgpt.pdf#page=18|Ouyang et al. 2022, §5.2, p.18]]
[^i]: [[raw/rafailov-2023-dpo.pdf#page=10|Rafailov et al. 2023, limitations, p.10]]
