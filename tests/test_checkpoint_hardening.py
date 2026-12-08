"""Failure-mode tests for the checkpoint runner; all work is disposable synthetic data."""
from __future__ import annotations

import json
import importlib.util
import os
import signal
import subprocess
import sys
import tempfile
import time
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
                "sys.argv[5]=='noop' and sys.exit(0);"
                "pathlib.Path(sys.argv[2]).write_text(os.environ['CHECKPOINT_TEST_VALUE']+'|'"
                "+sys.argv[4]+'|'+p['analysis_config']['version'])")
        plan = {"repo": str(ROOT), "min_free_disk_gb": 0, "env": self.plan_env,
                "analysis_config": self.analysis_config,
                "stages": [{"id": "stage", "command": [sys.executable, "-c", code,
                              str(self.plan_path), str(self.output), str(self.counter),
                              self.command_text, self.command_mode],
                            "inputs": [str(self.input)], "code": [], "outputs": [str(self.output)]}]}
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")

    def run_plan(self, *extra):
        return subprocess.run([sys.executable, "-I", str(RUNNER), "--plan", str(self.plan_path),
                               "--state-dir", str(self.state), *extra], capture_output=True, text=True, timeout=20)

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

    def test_zero_exit_without_generating_existing_output_is_rejected(self):
        self.assertEqual(self.run_plan().returncode, 0)
        old_output = self.output.read_bytes()
        old_checkpoint = (self.state / "stage.checkpoint.json").read_bytes()
        self.command_mode = "noop"
        self.write_plan()
        result = self.run_plan()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.output.read_bytes(), old_output)
        self.assertEqual((self.state / "stage.checkpoint.json").read_bytes(), old_checkpoint)
        self.assertIn("OUTPUT_NOT_GENERATED", result.stdout)

    def test_failed_forced_rerun_makes_old_checkpoint_ineligible(self):
        self.assertEqual(self.run_plan().returncode, 0)
        old_output = self.output.read_bytes()
        self.command_mode = "fail"
        self.write_plan()
        failed = self.run_plan("--force", "stage")
        self.assertEqual(failed.returncode, 1)
        self.assertEqual(self.output.read_bytes(), old_output)
        self.command_mode = "ok"
        self.write_plan()
        resumed = self.run_plan()
        self.assertNotIn("RESUMED stage", resumed.stdout)
        self.assertIn("COMPLETED stage", resumed.stdout)
        self.assertEqual(self.counter.read_text(encoding="utf-8"), "3")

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
        def workflow(root, interrupt_second=False):
            root.mkdir(parents=True, exist_ok=True)
            source = root / "source.txt"
            source.write_text("fixed", encoding="utf-8")
            out1, out2, out3 = (root / f"stage{i}.txt" for i in range(1, 4))
            counts = [root / f"count{i}.txt" for i in range(1, 4)]
            started = root / "stage2.started"
            cancel_child = root / "stage2.cancel"
            child_stopped = root / "stage2.child_stopped"
            stage1 = ("import pathlib,sys;p=pathlib.Path(sys.argv[2]);"
                      "p.write_text(str(int(p.read_text())+1) if p.exists() else '1');"
                      "pathlib.Path(sys.argv[1]).write_text('alpha')")
            stage2_normal = ("import pathlib,sys;p=pathlib.Path(sys.argv[2]);"
                             "p.write_text(str(int(p.read_text())+1) if p.exists() else '1');"
                             "pathlib.Path(sys.argv[1]).write_text(pathlib.Path(sys.argv[3]).read_text()+'|beta')")
            stage2_interrupt = (
                "import pathlib,sys,time;"
                "p=pathlib.Path(sys.argv[2]);p.write_text(str(int(p.read_text())+1) if p.exists() else '1');"
                "pathlib.Path(sys.argv[4]).write_text('ready');cancel=pathlib.Path(sys.argv[5]);"
                "exec('while not cancel.exists(): time.sleep(.05)');"
                "pathlib.Path(sys.argv[6]).write_text('stopped')"
            )
            stage3 = ("import pathlib,sys;p=pathlib.Path(sys.argv[2]);"
                      "p.write_text(str(int(p.read_text())+1) if p.exists() else '1');"
                      "pathlib.Path(sys.argv[1]).write_text(pathlib.Path(sys.argv[3]).read_text()+'|gamma')")
            plan = {"repo": str(ROOT), "min_free_disk_gb": 0, "stages": [
                {"id": "one", "command": [sys.executable, "-c", stage1, str(out1), str(counts[0])],
                 "inputs": [str(source)], "code": [], "outputs": [str(out1)]},
                {"id": "two", "command": [sys.executable, "-c",
                 stage2_interrupt if interrupt_second else stage2_normal,
                 str(out2), str(counts[1]), str(out1), str(started), str(cancel_child), str(child_stopped)],
                 "inputs": [str(out1)], "code": [], "outputs": [str(out2)], "depends_on": ["one"]},
                {"id": "three", "command": [sys.executable, "-c", stage3, str(out3), str(counts[2]), str(out2)],
                 "inputs": [str(out2)], "code": [], "outputs": [str(out3)], "depends_on": ["two"]},
            ]}
            plan_path = root / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            state_dir = root / "state"
            command = [sys.executable, "-I", str(RUNNER), "--plan", str(plan_path), "--state-dir", str(state_dir)]
            return plan, plan_path, state_dir, command, (out1, out2, out3), counts, started, cancel_child, child_stopped

        resumed = workflow(self.tmp / "interrupted", interrupt_second=True)
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        process = subprocess.Popen(
            resumed[3], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=creationflags, start_new_session=(os.name != "nt"),
        )
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not resumed[6].exists() and process.poll() is None:
            time.sleep(0.05)
        self.assertTrue(resumed[6].exists(), "stage two did not reach the interruption point")
        if os.name == "nt":
            process.terminate()
        else:
            os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=10)
        if os.name == "nt":
            resumed[7].write_text("cancel", encoding="utf-8")
            child_deadline = time.monotonic() + 5
            while time.monotonic() < child_deadline and not resumed[8].exists():
                time.sleep(0.05)
            self.assertTrue(resumed[8].exists(), "stage child did not exit after runner interruption")
        self.assertTrue((resumed[2] / "one.checkpoint.json").is_file())
        self.assertEqual(json.loads((resumed[2] / "two.attempt.json").read_text())["status"], "RUNNING")

        resumed[0]["stages"][1]["command"][2] = (
            "import pathlib,sys;p=pathlib.Path(sys.argv[2]);"
            "p.write_text(str(int(p.read_text())+1) if p.exists() else '1');"
            "pathlib.Path(sys.argv[1]).write_text(pathlib.Path(sys.argv[3]).read_text()+'|beta')"
        )
        resumed[1].write_text(json.dumps(resumed[0]), encoding="utf-8")
        result = subprocess.run(resumed[3], capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RESUMED one", result.stdout)
        self.assertEqual(resumed[5][0].read_text(), "1", "valid completed stage reran unnecessarily")

        fresh = workflow(self.tmp / "uninterrupted")
        clean = subprocess.run(fresh[3], capture_output=True, text=True, timeout=20)
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertEqual([p.read_bytes() for p in resumed[4]], [p.read_bytes() for p in fresh[4]])
        self.assertEqual(resumed[5][2].read_text(), "1")

    def test_relative_paths_resolve_from_declared_stage_cwd(self):
        cwd = self.tmp / "separate_workdir"
        (cwd / "inputs").mkdir(parents=True)
        (cwd / "outputs").mkdir()
        (cwd / "inputs" / "input.txt").write_text("relative-input", encoding="utf-8")
        code = "import pathlib,sys;pathlib.Path(sys.argv[2]).write_text(pathlib.Path(sys.argv[1]).read_text()+'|ok')"
        plan = {"repo": str(self.tmp), "min_free_disk_gb": 0, "stages": [{
            "id": "relative", "cwd": "separate_workdir", "command": [sys.executable, "-c", code,
            "inputs/input.txt", "outputs/result.txt"], "inputs": ["inputs/input.txt"],
            "code": [], "outputs": ["outputs/result.txt"]}]}
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        first = self.run_plan()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual((cwd / "outputs" / "result.txt").read_text(), "relative-input|ok")
        second = self.run_plan()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("RESUMED relative", second.stdout)

    def test_unsupported_execution_mode_fails_explicitly(self):
        plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        plan["execution_mode"] = "parallel"
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        result = self.run_plan()
        self.assertEqual(result.returncode, 2)
        self.assertIn("unsupported execution_mode", result.stderr)
        plan.pop("execution_mode")
        plan["stages"][0]["execution_mode"] = "parallel"
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        stage_result = self.run_plan()
        self.assertEqual(stage_result.returncode, 2)
        self.assertIn("unsupported execution_mode", stage_result.stderr)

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
