# Quality, Cost and Latency - Benchmark Report

**SYNTHETIC FIXTURE DATA. NOT A REAL MEASUREMENT OF JEV, CLAUDE CODE, OR ANY MODEL.**

Mode: fixtures
Rows: 6

## Strategy summary

| Strategy | Runs | Quality pass | Mean latency (ms) | Median latency (ms) | Estimated production cost | Generations | Jev production calls | Regenerations | Escalations | Human review |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 3 | 2/3 | 0 | 0 | 0.10700000 | 3 | 0 | 0 | 0 | 0 |
| cascade | 3 | 3/3 | 0 | 0 | 0.07027300 | 4 | 7 | 1 | 0 | 0 |

## Estimated cost change

Routed vs baseline: -34.32% (negative means the routed strategy had a lower estimated cost in this experiment).

## Fallback rates (cascade only)

- regeneration_rate: 0.3333
- escalation_rate: 0.0000
- human_review_rate: 0.0000

## By task and repetition

| Repeat | Task | Strategy | Models | Generations | Jev prod. calls | Latency ms | Quality gate | Quality pass | Delivered | Production cost | Regenerations | Escalations | Human review |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | quick | baseline | opus | 1 | 0 | 0 | pass | true | true | 0.01200000 | 0 | 0 | 0 |
| 1 | quick | cascade | haiku | 1 | 2 | 0 | pass | true | true | 0.00155670 | 0 | 0 | 0 |
| 1 | balanced | cascade | sonnet > sonnet | 2 | 3 | 0 | pass | true | true | 0.01662054 | 1 | 0 | 0 |
| 1 | balanced | baseline | opus | 1 | 0 | 0 | fail | false | true | 0.04000000 | 0 | 0 | 0 |
| 1 | deep | baseline | opus | 1 | 0 | 0 | pass | true | true | 0.05500000 | 0 | 0 | 0 |
| 1 | deep | cascade | opus | 1 | 2 | 0 | pass | true | true | 0.05209576 | 0 | 0 | 0 |

## Reading these columns

- Estimated cost is not an actual billed charge.
- Production cost excludes the extra audit used only to compare quality.
- A cascade result sent to human review is a draft, not automatically delivered content.
- Quality pass is an automated Jev metric on explicit requirements. It is not proof of factual truth.
- These rows are simulated. Do not treat the percentages as savings or as a model comparison.
