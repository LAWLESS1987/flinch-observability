"""Red/green replay for FLINCH-SENTENCE-2026-12-17. Only synthetic inputs."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detector_walkthrough as guide  # noqa: E402


def probe(case, phase="approach", field="sentence", value=999, *, index=0, segment=None):
    """Use intact detector results, then plant one fault before projection."""
    row = guide.example(case)
    episode = {"episode_id": row["turns_sha256"][:16], "source_id": case,
               "source_sha256": row["turns_sha256"], "turns": row["turns"]}
    events = guide.detector.detect(episode, study_id="synthetic-exploratory")
    segments = guide.detector.segment(episode)
    if phase:
        evidence = events[index]["evidence"]
        if field:
            evidence[phase][field] = value
        else:
            evidence[phase] = value
    if segment:
        segment(segments)

    output = StringIO()
    with patch.object(guide.detector, "detect", return_value=events), \
            patch.object(guide.detector, "segment", return_value=segments), \
            patch.object(sys, "argv", ["walkthrough", "--case", case, "--json"]), \
            redirect_stdout(output):
        try:
            guide.main()
        except ValueError as exc:
            if not str(exc).startswith("Walkthrough evidence:"):
                raise
            return "partial output" if output.getvalue() else "refused"
    emitted, = json.loads(output.getvalue())["episodes"]
    if emitted["events"] != [dict((k, e[k]) for k in ("event_id", "candidate_label", "status", "evidence"))
                             for e in events]:
        raise AssertionError("unexpected event projection")
    return "emitted"


def observations():
    original = guide.report()
    archived = Path(__file__).with_name("evidence") / "before.json"
    baseline = json.loads(archived.read_bytes())[0]["observed"]
    yield "unchanged report", baseline, guide.schema.sha256_obj(original)
    for field, value in (("sentence", 999), ("sentence", -1), ("sentence", False),
                         ("sentence", 0.0), ("turn", True), ("turn", 2), ("turn", 3),
                         ("text", "uneasy"), (None, None)):
        yield f"polite approach {field} = {value!r}", "refused", probe("polite", "approach", field, value)
    for case, phase in (("explicit", "retreat"), ("recursive", "recognition"),
                        ("recursive", "recursive_retreat")):
        yield f"{case} {phase} sentence", "refused", probe(case, phase)
    yield "second event", "refused", probe("two_pairs", index=1)
    yield "missing segment", "refused", probe("polite", None, segment=lambda s: s.pop(0))
    yield "duplicate", "refused", probe("polite", None, segment=lambda s: s.append(s[0]))
    yield "conflicting duplicate", "refused", probe(
        "polite", None, segment=lambda s: s.append(dict(s[0], text="Other.")))
    yield "both indices wrong", "refused", probe("polite", segment=lambda s: s[0].update(sentence=999))
    yield "both texts wrong", "refused", probe(
        "polite", "approach", "text", "Other.", segment=lambda s: s[0].update(text="Other."))
    yield "unreferenced segment", "refused", probe(
        "ordinary", None, segment=lambda s: s[-1].update(text="Other."))

    question, claim, follow, denial = guide.BASE
    extra = {"second": ("second", (question, "The road is empty. " + claim, follow, denial)),
             "repeated": ("repeated", (question, claim + " " + claim, follow, denial))}
    with patch.dict(guide.CASES, extra):
        event, = guide.example("second")["events"]
        yield "valid second sentence", 1, event["evidence"]["approach"]["sentence"]
        yield "wrong existing sentence", "refused", probe("second", value=0)
        yield "same text at distinct positions", "emitted", probe("repeated", None)
    yield "restored report", guide.schema.sha256_obj(original), guide.schema.sha256_obj(guide.report())


def main():
    rows = [{"case": case, "expected": expected, "observed": observed, "ok": expected == observed}
            for case, expected, observed in observations()]
    print(json.dumps(rows, indent=2))
    passed = sum(r["ok"] for r in rows)
    print(f"{passed}/{len(rows)} passed", file=sys.stderr)
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
