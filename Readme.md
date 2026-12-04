# ECDYSIS — Evolving Code and Instructions for Self-Improving Systems

> An experimental framework for systematic harness improvement through failure analysis, structured diagnosis, and iterative evaluation.

## Overview

ECDYSIS explores an iterative approach to improving AI agent performance by analyzing execution failures and using structured feedback to refine the agent's harness.

Rather than relying exclusively on manually written instructions or modifying the underlying model, the approach investigates how an agent's surrounding execution environment, instructions, and tool-use strategies can be systematically improved.

The project focuses on evaluating whether structured, evidence-driven harness evolution can improve task completion and reliability.

## References

- **Official Repository:** [cuiyu-ai/Ecdysis](https://github.com/cuiyu-ai/Ecdysis)
- **Research Paper:** [Ecdysis — arXiv:2609.11677](https://arxiv.org/pdf/2609.11677)

## Research Objectives

- Investigate the impact of harness design on AI agent performance.
- Identify recurring failure patterns through execution traces and evaluation results.
- Apply structured failure analysis to derive actionable improvements.
- Evaluate the effectiveness of evolved harnesses against baseline configurations.
- Establish a reproducible experimental workflow for iterative harness improvement.

## Experimental Methodology

The experimental design compares three configurations:

| Configuration | Description |
|---|---|
| **X — Baseline** | Original agent configuration without additional improvements. |
| **Y — Human-Improved Instructions** | Baseline configuration with manually refined instructions. |
| **Z₁ — ECDYSIS** | Harness improvement using the ECDYSIS methodology. |

The comparison helps distinguish improvements resulting from instruction refinement from those achieved through systematic harness evolution.

## ECDYSIS Workflow

The methodology involves the following stages:

1. **Failure Collection** — Gather execution failures and evaluation evidence.
2. **Failure Grouping** — Identify recurring patterns and categorize failure types.
3. **FDCR Analysis** — Apply structured Analyst, Critic, Engineer, and Moderator review.
4. **Specification Generation** — Convert diagnosed failures into structured improvement specifications.
5. **Harness Evolution** — Develop candidate improvements based on the specifications.
6. **Evaluation** — Run candidates against the evaluation tasks.
7. **Candidate Retention** — Retain improvements based on evaluation performance.

## Experimental Environment

The initial experimental environment uses:

- **Model:** Qwen3-8B
- **Domain:** Travel planning and booking
- **Environment:** Simulated traveler, flight, and booking tools
- **Training Tasks:** 40
- **Test Tasks:** 10

The evaluation process considers:
- Task completion and answer correctness.
- Required and forbidden tool usage.
- Compliance with task-specific constraints.
- Database state and booking outcomes.

## Initial Experimental Results

The initial baseline comparison produced the following results:

| Configuration | Training Tasks | Test Tasks |
|---|---:|---:|
| X — Baseline | 10/40 | 3/10 |
| Y — Human-Improved Instructions | 11/40 | 3/10 |
| Z₁ — ECDYSIS | Pending | Pending |

### Observed Failure Patterns

Initial evaluations revealed several recurring issues:

- Missing information lookups.
- Eligibility and constraint violations.
- Identifier confusion.
- Incomplete information retrieval.
- Incorrect or incomplete tool-use sequences.

These observations provide the basis for subsequent failure analysis and harness improvement.

## Work and Activities

This repository documents the practical and experimental work involved in the ECDYSIS project, including:

- Experimental environment setup and configuration.
- Baseline agent evaluation.
- Human-improved instruction development.
- Automated failure collection and categorization.
- FDCR-based failure analysis.
- Structured improvement specification development.
- Harness evolution experiments.
- Candidate evaluation and performance comparison.
- Experimental documentation and reproducibility.

## Current Progress

| Component | Status |
|---|---|
| Experimental environment | Completed |
| Baseline evaluation | Completed |
| Human-improved instruction evaluation | Completed |
| Failure collection and grouping | Established |
| FDCR analysis methodology | Established |
| Improvement specification | Established |
| ECDYSIS candidate evaluation | In progress |

## Research Direction

The broader objective is to investigate whether AI agent harnesses can evolve through structured feedback from their own execution failures.

ECDYSIS aims to contribute toward more reliable, adaptable, and systematically improvable agent systems.

## Repository Structure

The repository is organized around experimental configurations, evaluation, failure analysis, and documentation.

*The exact directory structure will depend on the implementation.*

## Reproducibility

Experimental configurations, task definitions, evaluation procedures, and results should be documented to support reproducibility and meaningful comparisons between different harness configurations.

## Acknowledgements

This project is part of ongoing research and experimentation in AI agents, agent harness engineering, and systematic improvement of AI-driven systems.