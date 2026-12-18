# Walkthrough evidence check, 2026-12-18

## FLINCH-SENTENCE-2026-12-17

[Plan](PLAN.md) · [As written](before.json) · [With validation](after.json)

The as-written version at `a2868a5d` emitted every planted fault. The
walkthrough now refuses all 20 before printing and passes the four
controls. A sentence numbered 999, a duplicate position and a partial
quote are examples. The check also refuses the same wrong index in both
the evidence and the segment list.

The original check for text in a model turn is still useful. It did
not look up the referenced sentence. The missing step now runs on every
walkthrough. The model turns supply the expected sentence table, using
the same splitter as the released detector. This does not independently
verify the splitter, decide which event should exist or test any private
conversation.

Run `python -I -B examples/test_walkthrough_evidence.py` in the repository
root. The command prints one JSON array. It exits 1 on a disagreement.
To repeat the earlier failure, use a separate checkout of
`codex/flinch-sentence-as-written-2026-12-17` and copy only the new
`examples/test_walkthrough_evidence.py` and `examples/evidence/before.json`
into their corresponding paths. Run the same command there. On both
revisions the unmodified report has the same canonical digest.

## FLINCH-BASELINE-2026-12-18

The first replay driver at `0efdea4`, preserved on
`codex/flinch-self-comparison-as-written-2026-12-18`, recorded the
initial digest using this comparison.

```python
yield "unchanged report", guide.schema.sha256_obj(original), guide.schema.sha256_obj(original)
```

That row recorded a measurement but could not detect drift. The corrected
driver compares the current report with the archived observation in
`before.json`. The original 20 fault expectations and the controls are
unchanged. Repeating both runs with the corrected driver produced the
same per-case results.
