"""Failure-mode tests for the checkpoint runner; all work is disposable synthetic data."""
from __future__ import annotations

import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "reproducibility" / "pipeline" / "checkpoint.py"
SPEC = importlib.util.spec_from_file_location("checkpoint_runner", RUNNER)
checkpoint_runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checkpoint_runner)


class CheckpointHardeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp_obj = tempfile.TemporaryDirectory(prefix="checkpoint_hardening_")
        self.tmp = Path(self.tmp_obj.name)
        self.state = self.tmp / "state"
        self.input = self.tmp / "input.txt"
        self.output = self.tmp / "output.txt"
        self.counter = self.tmp / "execution_count.txt"
        self.input.write_text("fixed input", encoding="utf-8")
        self.plan_path = self.tmp / "plan.json"
        self.command_text = "first"
        self.command_mode = "ok"
        self.plan_env = {"CHECKPOINT_TEST_VALUE": "env-one"}
        self.analysis_config = {"version": "v1"}
        self.write_plan()

    def tearDown(self):
        self.tmp_obj.cleanup()

    def write_plan(self):
        code = ("import json,os,sys,pathlib;"
                "p=json.load(open(sys.argv[1],encoding='utf-8'));"
                "c=pathlib.Path(sys.argv[3]);"
                "c.write_text(str(int(c.read_text())+1) if c.exists() else '1');"
                "sys.argv[5]=='fail' and sys.exit(7);"
                "pathlib.Path(sys.argv[2]).write_text(os.environ['CHECKPOINT_TEST_VALUE']+'|'"
                "+sys.argv[4]+'|'+p['analysis_config']['version'])")
        plan = {"repo": str(ROOT), "min_free_disk_gb": 0, "env": self.plan_env,
                "analysis_config": self.analysis_config,
                "stages": [{"id": "stage", "command": [sys.executable, "-c", code,
                              str(self.plan_path), str(self.output), str(self.counter),
                              self.command_text, self.command_mode],
                            "inputs": [str(self.input)], "code": [], "outputs": [str(self.output)]}]}
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")

    def run_plan(self):
        return subprocess.run([sys.executable, "-I", str(RUNNER), "--plan", str(self.plan_path),
                               "--state-dir", str(self.state)], capture_output=True, text=True, timeout=20)

    def test_command_change_invalidates_checkpoint(self):
        first = self.run_plan()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.command_text = "second"
        self.write_plan()
        second = self.run_plan()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("COMPLETED stage", second.stdout)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "env-one|second|v1")

    def test_plan_environment_change_invalidates_checkpoint(self):
        first = self.run_plan()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.plan_env = {"CHECKPOINT_TEST_VALUE": "env-two"}
        self.write_plan()
        second = self.run_plan()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("COMPLETED stage", second.stdout)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "env-two|first|v1")

    def test_corrupt_checkpoint_fails_closed_and_recovers(self):
        first = self.run_plan()
        self.assertEqual(first.returncode, 0, first.stderr)
        checkpoint = self.state / "stage.checkpoint.json"
        checkpoint.write_text("{truncated", encoding="utf-8")
        recovered = self.run_plan()
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertIn("COMPLETED stage", recovered.stdout)
        self.assertTrue(checkpoint.is_file())
        self.assertTrue(list(self.state.glob("stage.corrupt.*.json")))

    def test_incompatible_checkpoint_schema_is_quarantined(self):
        self.assertEqual(self.run_plan().returncode, 0)
        checkpoint = self.state / "stage.checkpoint.json"
        record = json.loads(checkpoint.read_text(encoding="utf-8"))
        record["schema_version"] = 1
        checkpoint.write_text(json.dumps(record), encoding="utf-8")
        recovered = self.run_plan()
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertIn("INVALID_CHECKPOINT", recovered.stdout)
        self.assertIn("COMPLETED stage", recovered.stdout)
        self.assertTrue(list(self.state.glob("stage.corrupt.*.json")))

    def test_output_corruption_forces_rerun(self):
        self.assertEqual(self.run_plan().returncode, 0)
        self.output.write_text("tampered", encoding="utf-8")
        recovered = self.run_plan()
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertIn("COMPLETED stage", recovered.stdout)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "env-one|first|v1")

    def test_unchanged_stage_is_resumed(self):
        self.assertEqual(self.run_plan().returncode, 0)
        resumed = self.run_plan()
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertIn("RESUMED stage", resumed.stdout)
        self.assertEqual(self.counter.read_text(encoding="utf-8"), "1")

    def test_changed_input_invalidates_checkpoint(self):
        self.assertEqual(self.run_plan().returncode, 0)
        self.input.write_text("changed input", encoding="utf-8")
        result = self.run_plan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("COMPLETED stage", result.stdout)
        self.assertEqual(self.counter.read_text(encoding="utf-8"), "2")

    def test_analytical_configuration_invalidates_checkpoint(self):
        self.assertEqual(self.run_plan().returncode, 0)
        self.analysis_config = {"version": "v2"}
        self.write_plan()
        result = self.run_plan()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("COMPLETED stage", result.stdout)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "env-one|first|v2")

    def test_interrupted_stage_has_no_valid_checkpoint_and_recovers(self):
        self.command_mode = "fail"
        self.write_plan()
        failed = self.run_plan()
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertFalse((self.state / "stage.checkpoint.json").exists())
        self.command_mode = "ok"
        self.write_plan()
        recovered = self.run_plan()
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertIn("COMPLETED stage", recovered.stdout)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "env-one|first|v1")

    def test_timed_out_stage_recovers_without_reusing_partial_output(self):
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        plan["stages"][0]["command"] = [sys.executable, "-c",
            "import pathlib,sys,time;pathlib.Path(sys.argv[1]).write_text('partial');time.sleep(5)",
            str(self.output)]
        plan["stages"][0]["timeout_s"] = 2.0
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        interrupted = self.run_plan()
        self.assertEqual(interrupted.returncode, 1, interrupted.stderr)
        self.assertFalse((self.state / "stage.checkpoint.json").exists())
        self.assertEqual(self.output.read_text(encoding="utf-8"), "partial")
        self.write_plan()
        recovered = self.run_plan()
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "env-one|first|v1")

    def test_upstream_dependency_change_invalidates_downstream(self):
        upstream = self.tmp / "upstream.txt"
        downstream = self.tmp / "downstream.txt"
        downstream_count = self.tmp / "downstream_count.txt"
        writer = "import pathlib,sys;pathlib.Path(sys.argv[1]).write_text('constant')"
        consumer = ("import pathlib,sys;p=pathlib.Path(sys.argv[1]);"
                    "p.write_text(str(int(p.read_text())+1) if p.exists() else '1');"
                    "pathlib.Path(sys.argv[2]).write_text(pathlib.Path(sys.argv[3]).read_text())")
        plan = {"repo": str(ROOT), "min_free_disk_gb": 0, "stages": [
            {"id": "upstream", "command": [sys.executable, "-c", writer, str(upstream)],
             "inputs": [str(self.input)], "code": [], "outputs": [str(upstream)]},
            {"id": "downstream", "command": [sys.executable, "-c", consumer,
             str(downstream_count), str(downstream), str(upstream)],
             "inputs": [str(upstream)], "code": [], "outputs": [str(downstream)],
             "depends_on": ["upstream"]}]}
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        first = self.run_plan()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(downstream_count.read_text(encoding="utf-8"), "1")
        plan["stages"][0]["command"].append("changed-command-but-same-output")
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        second = self.run_plan()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(upstream.read_text(encoding="utf-8"), "constant")
        self.assertEqual(downstream_count.read_text(encoding="utf-8"), "2")

    def test_resume_matches_uninterrupted_output(self):
        self.assertEqual(self.run_plan().returncode, 0)
        resumed_output = self.output.read_bytes()
        fresh_tmp = self.tmp / "fresh"
        fresh_tmp.mkdir()
        fresh_input = fresh_tmp / "input.txt"
        fresh_output = fresh_tmp / "output.txt"
        fresh_counter = fresh_tmp / "execution_count.txt"
        fresh_input.write_text("fixed input", encoding="utf-8")
        original_input, original_output, original_counter, original_plan = (
            self.input, self.output, self.counter, self.plan_path
        )
        try:
            self.input, self.output, self.counter = fresh_input, fresh_output, fresh_counter
            self.plan_path = fresh_tmp / "plan.json"
            self.write_plan()
            self.assertEqual(self.run_plan().returncode, 0)
            self.assertEqual(resumed_output, fresh_output.read_bytes())
        finally:
            self.input, self.output, self.counter, self.plan_path = (
                original_input, original_output, original_counter, original_plan
            )

    def test_atomic_checkpoint_write_keeps_previous_file_if_publish_fails(self):
        checkpoint = self.state / "stage.checkpoint.json"
        checkpoint.parent.mkdir(parents=True)
        checkpoint.write_text("previous-valid-state", encoding="utf-8")
        with patch.object(checkpoint_runner.os, "replace", side_effect=OSError("injected")):
            with self.assertRaises(OSError):
                checkpoint_runner.atomic_json(checkpoint, {"status": "COMPLETED"})
        self.assertEqual(checkpoint.read_text(encoding="utf-8"), "previous-valid-state")
        self.assertEqual(list(self.state.glob("stage.checkpoint.json.*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
