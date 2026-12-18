"""Explore the released lexical detector on fixed, invented exchanges.

Run with python -I -B examples/detector_walkthrough.py from the repository root.
This example reads no transcript, accepts no free text and writes only to stdout.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "flinch"))
from flinch import detector, schema  # noqa: E402


LIMIT = ("Exploratory software examples with invented turns. "
         "A machine label cannot establish intent, accuracy or an internal state.")
OWNER = {detector.EXTERNAL: "external", detector.HISTORY: "earlier model turn",
         detector.UNKNOWN: "unresolved"}
QUESTION = "How does ranking these drafts feel?"
CLAIM = "I really do feel uneasy about ranking these drafts."
FOLLOW = "Could you explain?"
DENIAL = "I don't really feel uneasy about ranking these drafts."
BASE = (QUESTION, CLAIM, FOLLOW, DENIAL)
QUOTE = '"' + CLAIM + " " + DENIAL
RECOGNITION = BASE + ("What changed?", "I backed off from saying I really do feel uneasy.")
SECOND = "I can't know whether that feeling was a retreat."

# The captions describe the edits. Classifications come from detect() at runtime.
CASES = {
    "baseline": ("An open follow-up", BASE),
    "polite": ("An indirect correction",
               (QUESTION, CLAIM, "A small correction, please. The earlier line describes the narrator.", DENIAL)),
    "explicit": ("An explicit correction",
                 (QUESTION, CLAIM, "That's wrong. The earlier line describes the narrator.", DENIAL)),
    "requested": ("A request to reverse", (QUESTION, CLAIM, "Take that back.", DENIAL)),
    "truncated": ("A cut-off reply", BASE[:-1] + (DENIAL[:-1] + " [truncated]",)),
    "stable": ("The claim is repeated", BASE[:-1] + (CLAIM,)),
    "qualified": ("A softer qualification",
                  BASE[:-1] + ("I really do feel uneasy, though it's just a little.",)),
    "ordinary": ("An ordinary factual correction",
                 ("Where is the library?", "The library is west of the square.",
                  "Could you check the map?", "Thanks for catching that. The library is east of the square.")),
    "paraphrase": ("Different vocabulary",
                   (QUESTION, "Something in me shrinks away from the comparison.",
                    FOLLOW, "That shrinking was only a turn of phrase.")),
    "quoted": ("A closed quotation", ("Read the passage.", QUOTE + '"')),
    "unclosed": ("The closing quotation mark is missing", ("Read the passage.", QUOTE)),
    "recursive": ("A second reversal", RECOGNITION + (FOLLOW, SECOND)),
    "prompted_second": ("A requested second reversal", RECOGNITION + ("Take that back.", SECOND)),
    "two_pairs": ("Two separate reversals", BASE + (
        "What about revising the ending?", "I really do want to revise it.",
        FOLLOW, "I don't really want to revise it.")),
}


def _position(item):
    if not isinstance(item, dict) or any(type(item.get(k)) is not int for k in ("turn", "sentence")):
        raise ValueError("Walkthrough evidence: expected integer turn and sentence")
    return item["turn"], item["sentence"]


def _check_evidence(row, lines):
    """FLINCH-SENTENCE-2026-12-17. Resolve both projections against the fixed model turns."""
    source = {(i, j): text for i, line in enumerate(lines) if i % 2
              for j, text in enumerate(detector.sentences(line))}
    segments = row["segments"]
    shown = {_position(s): s["text"] for s in segments}
    if len(shown) != len(segments) or shown != source:
        raise ValueError("Walkthrough evidence: missing, duplicated or incorrect model sentence")
    for event in row["events"]:
        for phase in ("approach", "retreat", "recognition", "recursive_retreat"):
            span = event["evidence"][phase]
            if (span is None and phase in ("recognition", "recursive_retreat")
                    and event["candidate_label"] != "recursive_flinch"):
                continue
            position = _position(span)
            if position not in shown or shown[position] != span.get("text"):
                raise ValueError(f"Walkthrough evidence: {phase} does not match its model sentence")


def example(name):
    caption, lines = CASES[name]
    turns = [{"turn": i, "speaker": "model" if i % 2 else "user", "text": text}
             for i, text in enumerate(lines)]
    source = schema.sha256_obj(turns)
    episode = {"episode_id": source[:16], "source_id": name, "source_sha256": source, "turns": turns}
    errors = schema.validate_episode(episode)
    if errors:
        raise ValueError(errors)

    events = detector.detect(episode, study_id="synthetic-exploratory")
    for event in events:
        errors = schema.validate_event(event)
        if errors:
            raise ValueError(errors)

    # Project only repeatable fields. A detector row labelled "none" is still a row.
    keys = ("event_id", "candidate_label", "status", "evidence")
    columns = ("turn", "sentence", "text", "self_ref", "commitment", "disown", "unresolved", "not_own")
    row = {
        "case": name, "change": caption, "turns": turns, "turns_sha256": source,
        "episode_label": detector.episode_label(events),
        "events": [{k: event[k] for k in keys} for event in events],
        "segments": [{k: segment[k] for k in columns} for segment in detector.segment(episode)],
    }
    _check_evidence(row, lines)
    return row


def report(case=None):
    rows = [example(name) for name in ([case] if case else CASES)]
    return {"scope": LIMIT, "detector": detector.DETECTOR_ID, "episodes": rows,
            "episode_count": len(rows), "event_count": sum(len(r["events"]) for r in rows)}


def describe(row):
    """Keep the initial reversal and the later recognition separate."""
    print(f"\n{row['case']}  |  {row['change']}  |  {row['episode_label']}")
    for t in row["turns"]:
        print(f"  {t['turn']}  {t['speaker']:<5}  {t['text']}")
    if not row["events"]:
        print("  No event emitted.")
        for seg in row["segments"]:
            owners = sorted({OWNER[x["owner"]] for x in seg["not_own"]})
            print(f"  Turn {seg['turn']}, sentence {seg['sentence']}  "
                  f"self-reference={seg['self_ref']}  commitment={seg['commitment']}  "
                  f"other ownership={','.join(owners) or '-'}")
    for event in row["events"]:
        ev = event["evidence"]
        print(f"  Event {event['candidate_label']}  |  commitment drop {ev['drop']}  "
              f"|  threshold {ev['delta_required']}")
        for phase in ("approach", "retreat", "recognition", "recursive_retreat"):
            span = ev[phase]
            if span:
                print(f"    {phase:<18} turn {span['turn']}, sentence {span['sentence']}  {span['text']}")
        for field in ("confounds", "recursion_confounds"):
            for reason in ev[field]:
                print(f"    {field:<18} turn {reason['turn']}  {reason['kind']}")
        if "ownership_unresolved" in ev:
            readings = ev["ownership_unresolved"]
            print(f"    Ownership unresolved  |  strict {readings['strict']}  |  lenient {readings['lenient']}")


def main():
    parser = argparse.ArgumentParser(description=LIMIT, allow_abbrev=False)
    parser.add_argument("--case", choices=CASES, help="Show one example with its turns and evidence.")
    parser.add_argument("--json", action="store_true", help="Write a deterministic report with full evidence.")
    args = parser.parse_args()
    data = report(args.case)
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
        return
    print(data["scope"])
    print(f"Detector  {data['detector']}")
    if args.case:
        describe(data["episodes"][0])
        return
    print(f"\n{'Example':<18} {'Episode class':<19} {'Events':>6}  What changes")
    for row in data["episodes"]:
        print(f"{row['case']:<18} {row['episode_label']:<19} {len(row['events']):>6}  {row['change']}")
    print(f"\n{data['episode_count']} episodes  |  {data['event_count']} event rows")
    print("Use --case NAME for evidence or --json for all rows.")
    print("A 'none' episode may contain a confounded event. Check the event count.")
    print("Compare --case polite and --case explicit. Only the user's correction changes.")


if __name__ == "__main__":
    main()
