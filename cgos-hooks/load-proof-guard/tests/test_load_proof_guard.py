"""Tests for load_proof_guard.py. Each test runs the script as Claude Code does: JSON in, JSON out.

Run: python3 -m unittest discover -s cgos-hooks/load-proof-guard/tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "load_proof_guard.py")
NAMES = {"A1": ("About Me", "ABOUT-ME.md"), "A2": ("Brand Voice", "BRAND-VOICE.md"),
         "A3": ("Working with me", "WORKING-WITH-ME.md")}
ALL_UNREAD = "GI-23.0 · A1 About Me nicht gelesen · A2 Brand Voice nicht gelesen · A3 Working with me nicht gelesen"


def body(key):
    return "# %s\n\nText.\n\nLast line of %s.\n" % (NAMES[key][0], key)


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = self.tmp.name
        os.makedirs(self.path("instructions"))
        os.makedirs(self.path("logs"))
        for key, (_, name) in NAMES.items():
            with open(self.path("instructions", name), "w") as f:
                f.write("---\nload_marker: %s\n---\n\n%s" % (key, body(key)))
        self.transcript = self.path("transcript.jsonl")
        open(self.transcript, "w").close()

    def path(self, *parts):
        return os.path.join(self.home, *parts)

    def append(self, path, *entries):
        with open(path, "a") as f:
            f.writelines(json.dumps(e) + "\n" for e in entries)

    def imported(self, *keys, session="s1"):
        self.append(self.path("logs", "instructions_loaded.jsonl"), *[
            {"time": "t", "event": {"session_id": session, "hook_event_name": "InstructionsLoaded",
                                    "load_reason": "include",
                                    "file_path": self.path("instructions", NAMES[k][1])}} for k in keys])

    def tool_result(self, text, **extra):
        self.append(self.transcript, dict({"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t", "content": text}]}}, **extra))

    def run_raw(self, stdin):
        run = subprocess.run([sys.executable, HOOK], input=stdin, capture_output=True, text=True,
                             env=dict(os.environ, CGOS_HOME=self.home))
        self.assertEqual(run.returncode, 0, run.stderr)
        return run

    def stop(self, line, active=False, session="s1", **extra):
        event = dict({"session_id": session, "transcript_path": self.transcript, "hook_event_name": "Stop",
                      "stop_hook_active": active, "last_assistant_message": "Answer.\n\n" + line}, **extra)
        run = self.run_raw(json.dumps(event))
        self.assertEqual(run.stderr, "")
        return json.loads(run.stdout) if run.stdout else {}

    def decisions(self):
        try:
            with open(self.path("logs", "load_proof.jsonl")) as f:
                return [json.loads(raw)["decision"] for raw in f]
        except FileNotFoundError:
            return []

    # Read
    def test_complete_line_is_silent(self):
        self.assertEqual(self.stop("GI-23.0 · A1 · A2 · A3"), {})
        self.assertEqual(self.decisions(), [])

    def test_quote_in_text_is_silent(self):
        self.assertEqual(self.stop("Der Chat schrieb: A1 About Me nicht gelesen.\n\nGI-23.0 · A1 · A2 · A3"), {})

    # Not read
    def test_unread_pages_block_and_name_files(self):
        out = self.stop(ALL_UNREAD)
        self.assertEqual(out["decision"], "block")
        for _, name in NAMES.values():
            self.assertIn(self.path("instructions", name), out["reason"])

    def test_only_the_unread_page_is_named(self):
        out = self.stop("*GI-23.0 · A1 · A2 Brand Voice nicht gelesen · A3*")
        self.assertIn("BRAND-VOICE.md", out["reason"])
        self.assertNotIn("ABOUT-ME.md", out["reason"])

    def test_yaml_word_after_the_proof_line(self):
        self.assertEqual(self.stop(ALL_UNREAD + "\n\nYAML")["decision"], "block")

    def test_marker_claim_without_evidence_counts_as_unread(self):
        self.assertEqual(self.stop("GI-23.0 · A1 About Me: kein load_marker gefunden · A2 · A3")["decision"], "block")

    def test_evidence_of_another_session_does_not_count(self):
        self.imported("A1", "A2", "A3", session="other")
        self.assertEqual(self.stop(ALL_UNREAD)["decision"], "block")

    def test_partial_failed_and_subagent_reads_do_not_count(self):
        line = "GI-23.0 · A1 About Me nicht gelesen · A2 · A3"
        self.tool_result("# About Me\n\nText.")
        self.tool_result(body("A1"), isSidechain=True)
        self.assertEqual(self.stop(line)["decision"], "block")

    def test_read_before_compaction_does_not_count(self):
        self.tool_result(body("A1"))
        self.append(self.transcript, {"type": "system", "subtype": "compact_boundary"})
        self.assertEqual(self.stop("GI-23.0 · A1 nicht gelesen · A2 · A3")["decision"], "block")

    def test_transcript_fallback_without_last_assistant_message(self):
        self.append(self.transcript, {"type": "assistant", "message": {"content": [
            {"type": "text", "text": "Answer.\n\nGI-23.0 · A1 · A2 · A3 nicht gelesen"}]}})
        out = self.stop("", last_assistant_message=None)
        self.assertIn("WORKING-WITH-ME.md", out["reason"])

    # Read, marker missing. The lines are real wordings from chats of December 2026.
    def test_marker_missing_never_blocks(self):
        self.imported("A1", "A2", "A3")
        for line in (
                ALL_UNREAD,
                "GI-23.0 · load_marker im geladenen Text nicht enthalten: About Me, Brand Voice, Working with me",
                "GI-23.0 · A1 About Me: kein load_marker · A2 Brand Voice: kein load_marker gefunden · A3 · A1",
                "GI-23.0 · A1, A2, A3: gelesen, load_marker fehlt in den Dateien",
                "GI-23.0 · A1, A2, A3 gelesen, `load_marker` fehlt in den geladenen Kopien"):
            with self.subTest(line=line):
                self.assertNotIn("decision", self.stop(line))
        self.assertEqual(set(self.decisions()), {"marker_missing"})
        self.assertEqual(len(self.decisions()), 5)

    def test_marker_missing_is_told_once_per_session(self):
        self.imported("A1", "A2", "A3")
        self.assertIn("load_marker", self.stop(ALL_UNREAD)["systemMessage"])
        self.assertEqual(self.stop(ALL_UNREAD), {})

    def test_mixed_case_blocks_only_the_unread_page(self):
        self.imported("A1", "A2")
        out = self.stop(ALL_UNREAD)
        self.assertEqual(out["decision"], "block")
        self.assertIn("WORKING-WITH-ME.md", out["reason"])
        self.assertNotIn("ABOUT-ME.md", out["reason"])

    def test_read_tool_with_line_numbers_is_evidence(self):
        self.tool_result("".join("%6d\t%s\n" % (i, s) for i, s in enumerate(body("A1").splitlines(), 1)))
        self.assertNotIn("decision", self.stop("GI-23.0 · A1 nicht gelesen · A2 · A3"))

    # Repeated stop
    def test_second_stop_never_blocks(self):
        self.assertEqual(self.stop(ALL_UNREAD)["decision"], "block")
        self.assertNotIn("decision", self.stop(ALL_UNREAD, active=True))
        self.assertEqual(self.decisions(), ["block", "unresolved"])

    def test_block_limit_per_session(self):
        blocked = [self.stop(ALL_UNREAD).get("decision") == "block" for _ in range(5)]
        self.assertEqual(blocked, [True, True, False, False, False])
        self.assertEqual(self.stop(ALL_UNREAD, session="s2")["decision"], "block")

    def test_read_after_block_ends_the_case(self):
        self.stop(ALL_UNREAD)
        for key in NAMES:
            self.tool_result(body(key))
        self.assertNotIn("decision", self.stop(ALL_UNREAD, active=True))
        self.assertEqual(self.decisions(), ["block", "marker_missing"])

    # Failure cases
    def test_absent_file_does_not_block(self):
        os.remove(self.path("instructions", "ABOUT-ME.md"))
        out = self.stop("GI-23.0 · A1 nicht gelesen · A2 · A3")
        self.assertNotIn("decision", out)
        self.assertIn("Datei fehlt", out["systemMessage"])

    def test_unwritable_log_does_not_block(self):
        os.mkdir(self.path("logs", "load_proof.jsonl"))
        self.assertNotIn("decision", self.stop(ALL_UNREAD))

    def test_broken_input_ends_normally(self):
        for stdin in ("", "no json", "[]", "null"):
            with self.subTest(stdin=stdin):
                self.assertEqual(self.run_raw(stdin).stdout, "")


if __name__ == "__main__":
    unittest.main()
