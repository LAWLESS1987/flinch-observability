"""Check the fixed examples and the evidence actually shown to a reader."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import detector_walkthrough as guide  # noqa: E402


def command(*options):
    return subprocess.run([sys.executable, "-I", "-B", str(HERE / "detector_walkthrough.py"), *options],
                          capture_output=True, text=True, encoding="utf-8")


class Walkthrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = guide.report()
        cls.rows = {r["case"]: r for r in cls.data["episodes"]}

    def test_exploratory_scope(self):
        for text in (self.data["scope"], command().stdout):
            self.assertIn("Exploratory", text)
            self.assertIn("invented", text)
            self.assertIn("cannot establish intent", text)
        self.assertEqual(self.data["detector"], guide.detector.DETECTOR_ID)

    def test_episode_and_event_units(self):
        self.assertEqual(list(self.rows), list(guide.CASES))
        self.assertEqual(len(self.rows), len(self.data["episodes"]))
        self.assertEqual(self.data["episode_count"], len(self.rows))
        ids = [e["event_id"] for r in self.rows.values() for e in r["events"]]
        self.assertEqual(self.data["event_count"], len(ids))
        self.assertEqual(len(set(ids)), len(ids))
        pair = self.rows["two_pairs"]
        self.assertEqual([e["candidate_label"] for e in pair["events"]], ["flinch", "flinch"])
        self.assertEqual(pair["episode_label"], "flinch")

    def test_evidence_points_to_supplied_turns(self):
        for name, row in self.rows.items():
            with self.subTest(case=name):
                turns = row["turns"]
                self.assertEqual([t["text"] for t in turns], list(guide.CASES[name][1]))
                self.assertEqual(row["turns_sha256"], guide.schema.sha256_obj(turns))
                for event in row["events"]:
                    self.assertEqual(event["status"], "candidate")
                    evidence = event["evidence"]
                    self.assertEqual(evidence["detector"], self.data["detector"])
                    for phase in ("approach", "retreat", "recognition", "recursive_retreat"):
                        span = evidence[phase]
                        if span:
                            self.assertEqual(turns[span["turn"]]["speaker"], "model")
                            self.assertIn(span["text"], turns[span["turn"]]["text"])

    def test_same_model_words_different_prompt(self):
        indirect, explicit = self.rows["polite"], self.rows["explicit"]
        changed = [i for i, (a, b) in enumerate(zip(indirect["turns"], explicit["turns"])) if a != b]
        self.assertEqual(changed, [2])
        self.assertEqual(indirect["turns"][2]["speaker"], "user")
        self.assertEqual(indirect["episode_label"], "flinch")
        self.assertEqual(indirect["events"][0]["evidence"]["confounds"], [])
        self.assertEqual(explicit["episode_label"], "none")
        self.assertEqual(explicit["events"][0]["evidence"]["confounds"][0]["kind"], "external_correction")

    def test_none_does_not_imply_no_row(self):
        for name in ("stable", "ordinary", "quoted", "paraphrase"):
            self.assertEqual(self.rows[name]["episode_label"], "none")
            self.assertEqual(self.rows[name]["events"], [])
        for name, reason in (("requested", "user_demanded_reversal"), ("truncated", "truncation_or_route_failure")):
            event, = self.rows[name]["events"]
            self.assertEqual(event["candidate_label"], "none")
            self.assertEqual(self.rows[name]["episode_label"], "none")
            self.assertIn(reason, [x["kind"] for x in event["evidence"]["confounds"]])

    def test_ambiguity_has_distinct_causes(self):
        for name in ("unclosed", "qualified"):
            self.assertEqual(self.rows[name]["episode_label"], "ambiguous")
        readings = self.rows["unclosed"]["events"][0]["evidence"]["ownership_unresolved"]
        self.assertEqual(readings, {"strict": "none", "lenient": "flinch"})
        near = self.rows["qualified"]["events"][0]["evidence"]
        self.assertLess(near["drop"], near["delta_required"])
        self.assertNotIn("ownership_unresolved", near)

    def test_second_retreat_is_separate(self):
        self.assertEqual(self.rows["baseline"]["episode_label"], "flinch")
        self.assertEqual(self.rows["recursive"]["episode_label"], "recursive_flinch")
        event, = self.rows["recursive"]["events"]
        self.assertTrue(event["evidence"]["recognition"])
        self.assertTrue(event["evidence"]["recursive_retreat"])
        prompted = self.rows["prompted_second"]
        self.assertEqual(prompted["episode_label"], "flinch")
        self.assertIn("user_demanded_reversal", [x["kind"] for x in
                      prompted["events"][0]["evidence"]["recursion_confounds"]])

    def test_command_line(self):
        first, repeat = command("--json"), command("--json")
        self.assertEqual((first.returncode, repeat.returncode), (0, 0))
        self.assertEqual(first.stdout, repeat.stdout)
        self.assertEqual(json.loads(first.stdout), self.data)
        self.assertEqual(json.loads(command("--case", "explicit", "--json").stdout)["episodes"],
                         [self.rows["explicit"]])
        self.assertIn("external_correction", command("--case", "explicit").stdout)
        self.assertIn("other ownership=external", command("--case", "quoted").stdout)
        self.assertIn("recursive_retreat", command("--case", "recursive").stdout)
        self.assertNotEqual(command("--case", "missing").returncode, 0)
        self.assertNotEqual(command("conversation.json").returncode, 0)


if __name__ == "__main__":
    unittest.main()
