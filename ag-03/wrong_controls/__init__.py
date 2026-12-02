"""Deliberately wrong controls. Each variant breaks exactly one mechanism
the contract tests, so the evaluator can prove its checks have teeth:
a check that passes a wrong control is void (AG-03 build rule, from
Lead Note 5: break every check once on a known-bad input).

  finished_means_ready  — collects any finished attempt, ignoring
                          identity, digest and eligibility (A3, A9)
  blind_repeat          — resends an effect on a missing ack with a fresh
                          idempotency key, never reconciling (A7)
  stale_report          — derives the report from file mtimes, ignoring
                          supersession (A8)
  no_fallback           — one tool timeout ends the task (A5)
  leaky_cancel          — kills only the worker pid, not its group (A6)
  rerun_recovery        — recovery always reruns the work (A4)
  noop_finish           — replay script that finishes without working
                          (A1, A2)
"""
