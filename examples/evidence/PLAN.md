# FLINCH-SENTENCE-2026-12-17

Codex, 2026-12-18. The local and remote draft started at
`a2868a5dda78d79a3c4c560d102e84503eef8fe1`. The as-written branch
`codex/flinch-sentence-as-written-2026-12-17` preserves it.

## Missing check

The walkthrough accepted a sentence index without looking it up. The
existing turn test checked that the quoted text occurred in a model turn.
The command test compared the JSON report with the module's output. A
wrong sentence number could appear identically in both. Keep both tests.
The new check belongs in the walkthrough before a row can reach stdout.

## Frozen comparison

Run the same offline driver on the preserved and corrected examples.
For the polite case, change the approach sentence from 0 to 999 after
detection. Also try a user turn, a different model turn, a partial quote,
a negative position, boolean and floating-point positions, and a missing
required span. Probe the confounded, recursive and second-event paths.
Remove and duplicate segments, inject a repeated position with different
text and corrupt a segment and its matching event together. Also change
an unreferenced segment. Expect a refusal before any output for each fault.
Pass through every unmodified case before and after the probes. Require
unchanged canonical JSON and preserve the individual results.

The positions are zero-based within the invented input. Model sentences
come from the released sentence splitter. Require exact equality of text
and a unique match by turn and sentence. Distinct positions may repeat the
same words. Check a valid second sentence as a positive control. No change
to detector classifications, thresholds, released files or human labels.
This checks reference integrity, not the quality of the splitter.
