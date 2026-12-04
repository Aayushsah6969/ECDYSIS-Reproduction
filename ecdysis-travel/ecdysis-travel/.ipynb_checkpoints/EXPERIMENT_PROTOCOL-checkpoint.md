# Draft experimental protocol

- 40 training tasks (T01-T40), 10 held-out tasks (T41-T50).
- Compare X baseline, Y human-modified, Z1 ECDYSIS, and Z2 coding-agent evolution.
- Reset environment state before every task.
- Keep model/server configuration, evaluator version, task set, and step limit fixed across comparisons.
- Freeze harnesses before evaluating held-out tasks; do not tune against T41-T50.
- Record raw trajectories, per-task scores, aggregate scores, candidate validity, and acceptance decisions.
- Candidate acceptance target: valid candidate and strict improvement on training score.
- **Evaluator caveat:** this starter currently uses a lightweight keyword-based score plus required/forbidden tool checks. That is not yet a fully validated semantic/state-transition evaluator. Strengthen and test scoring, freeze it, then rerun all configurations before reporting final scores.
- This starter does not yet integrate official ECDYSIS FDCR/evolution code. Do not claim Z1/Z2 results until those experiments are implemented and run.
