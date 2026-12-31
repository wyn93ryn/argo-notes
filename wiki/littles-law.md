---
title: Little's Law
tags: [field/humanities, topic/management]
type: concept
sources: [little-graves-2008]
created: 2026-12-23
last_checked: 2026-12-23
memorize: false
---

# ![[assets/pixel/humanities.svg|32]] Little's Law

The average number of items in a system equals their average arrival rate times the average time each spends in it.[^a]

$$L = \lambda W$$

| Symbol | Meaning[^a] | Units (example) |
|---|---|---|
| $L$ | average number of items in the system | items |
| $\lambda$ | average number arriving per unit time | items/day |
| $W$ | average time an item spends in the system | days |

Inference: $\lambda$ and $W$ must use the same time unit, or the product is not a count.

## Assumptions

- Steady state: the underlying processes are stationary.[^a]
- No assumption is needed about the number of servers, the queue layout, the service or inter-arrival distributions, or the service order.[^a]
- It also holds exactly, without stationarity, over a finite window that starts and ends with the system empty.[^c]

## Example: maternity ward

Five births a day; 90% stay 2 days and 10% stay 7, so $W = 2.5$ days and $L = 12.5$ mothers. This is an average, so the ward needs more beds than that to meet peaks.[^b]

```python
arrivals_per_day = 5
mean_stay_days = 0.9 * 2 + 0.1 * 7
print(mean_stay_days, arrivals_per_day * mean_stay_days)
```

Output:

```
2.5 12.5
```

## Where it misleads

- It gives averages only; sizing for peaks needs queueing models or simulation.[^b]

> [!note] Inference: a rounding in the source
> The chapter's housing example gets 75 houses a year from $L = 25$ and $W = 120$ days.[^d] With a 365-day year, $25/120 \times 365 \approx 76$. The figure of 75 matches a 360-day year.

## Connections

> [!note] Inference
> - Estimating follow-up load from [[hypertension-diagnosis-and-targets]].
> - Limiting how many [[pdsa-cycle]] tests run at once.

[^a]: [[raw/little-graves-2008-littles-law.pdf#page=2|Little & Graves, p.82 (PDF p.2)]]
[^b]: [[raw/little-graves-2008-littles-law.pdf#page=6|Little & Graves, p.86 (PDF p.6)]]
[^c]: [[raw/little-graves-2008-littles-law.pdf#page=8|Little & Graves, p.88 (PDF p.8)]]
[^d]: [[raw/little-graves-2008-littles-law.pdf#page=7|Little & Graves, p.87 (PDF p.7)]]
