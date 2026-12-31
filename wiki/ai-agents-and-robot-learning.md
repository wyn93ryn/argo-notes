---
title: "AI agents and robot learning"
tags: [field/ai, topic/robotics, topic/dl]
type: framework
sources: [yao-2022-react, brohan-2023-rt2]
created: 2026-12-24
last_checked: 2026-12-24
memorize: false
---

# ![[assets/pixel/ai.svg|32]] AI agents and robot learning

Two ways for language models to act: calling tools (ReAct) and moving robots (RT-2).[^a][^c]

## ReAct: reason, act, observe

- The model alternates reasoning steps with actions that fetch outside information.[^a]
- On question answering and fact checking, using a Wikipedia tool reduced invented facts and error build-up compared with reasoning alone.[^a]
- It beat imitation and reinforcement learning by 34 and 10 percentage points on two interactive benchmarks.[^a]
- Combining ReAct with internal reasoning worked best overall.[^b]

## RT-2: vision-language-action models

- Robot actions are written as text tokens, so one model learns from web data and robot data together.[^c]
- In about 6,000 trials it generalised better to new objects and followed commands absent from the robot data.[^c]

## Where it fails

- RT-2 gains no new physical motions from web data; its skills stay within those in the robot data.[^d]
- The largest RT-2 model runs at only 1 to 3 decisions a second.[^e]

## Connections

> [!note] Inference
> - A slow control loop matters less on a ship than on a robot arm, but the need for human oversight is shared with [[autonomous-ships-and-s100]].
> - The reason-act-observe loop resembles [[pdsa-cycle]].
> - Built on [[transformer-attention]].

[^a]: [[raw/yao-2022-react.pdf#page=1|Yao et al. 2022, abstract, p.1]]
[^b]: [[raw/yao-2022-react.pdf#page=3|Yao et al. 2022, §1, p.3]]
[^c]: [[raw/brohan-2023-rt2.pdf#page=1|Brohan et al. 2023, abstract, p.1]]
[^d]: [[raw/brohan-2023-rt2.pdf#page=11|Brohan et al. 2023, §5, p.11]]
[^e]: [[raw/brohan-2023-rt2.pdf#page=6|Brohan et al. 2023, §3, p.6]]
