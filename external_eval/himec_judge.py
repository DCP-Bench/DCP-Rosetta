"""Two-phase pinned-core judging bridge (Apptainer + runlimit via DCP-Runner/sortie, or evaluation.engine).

Judges a portable `external_eval` run folder (copied from Windows or local) for BOTH:
- `final` (`workspace/submission/` -> `verdict.json`, `report.json`)
- `attempt_01` (`attempts/attempt_01/` -> `verdict_attempt_01.json`, `report_attempt_01.json`)

Phase 1 runs every submission inside pinned single-core containers (`--jobs 16`, no host reference
solver competing for CPU) and caches per-trial container outcomes (`runs_<target>.json`) so an
interrupted run resumes cleanly.
Phase 2 groups runs by `(problem, instance_index)` and opens ONE `ReferenceSession` per instance
across all solvers and arms (24x-48x faster validation), records candidate objective vs. reference
optimum for suboptimal optimization solutions, writes verdicts, and emits a combined Experiment 1
summary (`experiment1_summary.json`).

Example on a Linux server with Apptainer + runlimit:
    PYTHONPATH=/path/to/DCP-Rosetta:/path/to/DCP-Runner/src \\
      /path/to/venv/bin/python -m external_eval.himec_judge \\
        --work-root /path/to/runs --run-id card-multi-v1 \\
        --data /path/to/DCP-Rosetta/bench/dataset \\
        --target both --jobs 16 --backend runlimit \\
        --apptainer /path/to/bin/apptainer \\
        --images /path/to/sandboxes \\
        --pool 0-15
"""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import queue
import shlex
import statistics
import sys
import tempfile
import threading

from bench.dcp_bench.reference import ReferenceSession
from evaluation.results import EvaluationError

from . import __main__ as cli
from . import aspbench, dcpbench, judge

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ("final", "attempt_01", "both")


def parse_cpu_pool(text):
    """Parse `'0-7,32-39'` into `[0, 1, ..., 7, 32, ..., 39]`."""
    if not text:
        return None
    cpus = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        low, sep, high = part.partition("-")
        cpus.extend(range(int(low), int(high) + 1) if sep else [int(low)])
    return cpus


def _target_paths(trial_dir, target):
    if target == "final":
        return trial_dir / "workspace" / "submission", trial_dir / "verdict.json", trial_dir / "runs_final.json"
    return trial_dir / "attempts" / target, trial_dir / f"verdict_{target}.json", trial_dir / f"runs_{target}.json"


class RunlimitRunner:
    """Runs submissions in Apptainer under `sortie` + `runlimit` on pinned single-core slots."""

    def __init__(self, *, jobs, apptainer="apptainer", images="images", ids=None, tag=None, pool=None,
                 mem_mb=2048, dcp_runner_src=None):
        if dcp_runner_src:
            src = str(Path(dcp_runner_src).resolve())
            if src not in sys.path:
                sys.path.insert(0, src)
        from sortie.sandbox.apptainer import Apptainer
        from sortie.sandbox.base import Image, Spec
        self._Image = Image
        self._Spec = Spec
        self.backend = Apptainer(apptainer=apptainer, images=images, ids=ids, tag=tag, pool=parse_cpu_pool(pool))
        self.slots = queue.Queue()
        for slot in self.backend.slots(jobs, cpus=1, mem_mib=mem_mb):
            self.slots.put(slot)

    STDOUT_START = "__DCP_EXTERNAL_STDOUT_START__\n"
    STDERR_SPLIT = "\n__DCP_EXTERNAL_STDERR_SPLIT__\n"

    def run(self, solver_id, files, script, timeout, *, memory_mb=2048):
        slot = self.slots.get()
        try:
            with tempfile.TemporaryDirectory(prefix="dcp_himec_") as temp:
                staging = Path(temp)
                staging.chmod(0o755)
                for name, data in files.items():
                    path = staging / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.parent.chmod(0o755)
                    path.write_bytes(data)
                    path.chmod(0o644)
                # runlimit/runexec merges stdout and stderr (including Apptainer startup warnings)
                # into one stream. Frame the submission's stdout and capture stderr into /tmp.
                wrapped = (
                    f"printf '{self.STDOUT_START}'; ( {script} ) 2>/tmp/_dcp_sub_stderr; _dcp_rc=$?; "
                    f"printf '{self.STDERR_SPLIT}'; cat /tmp/_dcp_sub_stderr 2>/dev/null; exit $_dcp_rc"
                )
                spec = self._Spec(
                    image=self._Image(solver_id),
                    command=["sh", "-c", wrapped],
                    binds=[(str(staging), "/input", "ro")],
                    cwd="/tmp",
                    network=False,
                )
                try:
                    outcome = self.backend.run(spec, time_s=timeout, mem_mib=memory_mb, cpus=1, slot=slot)
                except Exception as error:
                    return judge.Outcome(None, "", "", 0.0, error=f"infrastructure_error: {error}"), {}
            timed_out = outcome.termination == "time"
            oom = outcome.termination == "memory"
            raw_out = outcome.stdout or ""
            if self.STDOUT_START in raw_out:
                _, raw_out = raw_out.split(self.STDOUT_START, 1)
            if self.STDERR_SPLIT in raw_out:
                stdout, sep_err = raw_out.rsplit(self.STDERR_SPLIT, 1)
                stderr = (sep_err + "\n" + (outcome.stderr or "")).strip()
            else:
                stdout, stderr = raw_out, (outcome.stderr or "")
            if oom:
                stderr = (stderr + "\n[runlimit: memory limit exceeded]").strip()
            extra = {
                "wall_seconds": round(outcome.wall_s, 3) if outcome.wall_s is not None else None,
                "cpu_seconds": round(outcome.cpu_s, 3) if outcome.cpu_s is not None else None,
                "peak_mib": round(outcome.peak_mib, 1) if outcome.peak_mib is not None else None,
                "termination": outcome.termination,
            }
            return judge.Outcome(outcome.exit, stdout, stderr,
                                 outcome.wall_s if outcome.wall_s is not None else 0.0,
                                 timed_out=timed_out), extra
        finally:
            self.slots.put(slot)


class EngineRunner:
    """Fallback runner using `DCP-Rosetta`'s `evaluation.engine` (Docker / Podman / Apptainer)."""

    def __init__(self, run_fn=None):
        self.run_fn = run_fn or judge.run_in_image

    def run(self, solver_id, files, script, timeout, *, memory_mb=2048):
        outcome = self.run_fn(solver_id, files, script, timeout, memory_mb=memory_mb)
        extra = {"wall_seconds": round(outcome.seconds, 3), "cpu_seconds": None, "peak_mib": None,
                 "termination": "time" if outcome.timed_out else None}
        return outcome, extra


def _execute_trial(trial, task, sub_dir, cache_path, runner, *, timeout, memory_mb,
                   benchmark_name=dcpbench.NAME, force_exec=False):
    """Phase 1: run one submission across a task's judged instances, caching raw outcomes."""
    if not force_exec and cache_path.is_file():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    if not (sub_dir / "run.sh").is_file():
        payload = {"status": "no_submission", "detail": f"{sub_dir.name}/run.sh does not exist", "runs": []}
        cli.write_json(cache_path, payload)
        return payload
    try:
        files = judge.submission_files(sub_dir)
    except ValueError as error:
        payload = {"status": "no_submission", "detail": str(error), "runs": []}
        cli.write_json(cache_path, payload)
        return payload

    runs = []
    inst_list = (dcpbench.instances(task) or [None]) if benchmark_name == dcpbench.NAME else [None]
    for index, instance in enumerate(inst_list):
        data = dict(files)
        if instance is None:
            name, args = "embedded", ()
        else:
            name, args = instance.get("name", f"#{index}"), (dcpbench.INSTANCE_FILE,)
            data[dcpbench.INSTANCE_FILE] = json.dumps(instance).encode("utf-8")
        tail = "".join(" " + shlex.quote(a) for a in args)
        script = f"{judge.solver(trial['solver'])['setup']}cp -r /input /tmp/work && cd /tmp/work && exec sh run.sh{tail}"
        outcome, extra = runner.run(trial["solver"], data, script, timeout, memory_mb=memory_mb)
        solution = None if (outcome.error or outcome.timed_out) else judge.extract_solution(outcome.stdout)
        record = {
            "index": index,
            "instance": name,
            "exit_code": outcome.code,
            "run_seconds": round(outcome.seconds, 3),
            **extra,
            "timed_out": outcome.timed_out,
            "error": outcome.error,
            "solution": solution,
            "stdout_tail": outcome.stdout[-2000:] if solution is None else "",
            "stderr_tail": outcome.stderr[-2000:],
        }
        runs.append(record)
        # No JSON / timeout / infra error on this instance already fails the task; skip remaining instances.
        if outcome.error or outcome.timed_out or solution is None:
            break
    payload = {"status": "executed", "runs": runs}
    cli.write_json(cache_path, payload)
    return payload


def _validate_target(work_items, by_id, *, target, reference_threads=4):
    """Phase 2: share ONE ReferenceSession per `(problem, instance_index)` across all trials."""
    groups = {}
    for trial, sub_dir, verdict_path, exec_data in work_items:
        if exec_data.get("status") != "executed":
            continue
        task = by_id[trial["task"]]
        for run_rec in exec_data["runs"]:
            if run_rec.get("solution") is not None:
                groups.setdefault((task.problem, run_rec["index"]), []).append((trial["folder"], task, run_rec))

    checks = {}  # (folder, index) -> (verdict, detail, metrics)
    lock = threading.Lock()

    def validate_group(item):
        (problem, index), members = item
        task = members[0][1]
        insts = dcpbench.instances(task)
        instance = insts[index] if insts else {}
        session = None
        session_error = None
        try:
            session = ReferenceSession(dcpbench._source(task), instance, dcpbench.REFERENCE_TIMEOUT)
        except EvaluationError as error:
            session_error = ("validator_error", f"{error.reason}: {error.detail}", {})
        try:
            for folder, member_task, run_rec in members:
                if session_error is not None:
                    res = session_error
                else:
                    res = dcpbench.check_detail(member_task, instance, run_rec["solution"], session=session)
                with lock:
                    checks[(folder, index)] = res
        finally:
            if session is not None:
                session.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, reference_threads)) as pool:
        list(pool.map(validate_group, groups.items()))

    verdicts = []
    for trial, sub_dir, verdict_path, exec_data in work_items:
        base_meta = {key: trial[key] for key in ("id", "folder", "task", "tier", "solver", "arm", "model", "seed")}
        session_rec = trial.get("session")
        if exec_data.get("status") == "no_submission":
            row = {**base_meta, "session": session_rec, "status": "no_submission", "detail": exec_data["detail"]}
        else:
            files = judge.submission_files(sub_dir)
            checked, final_row = [], None
            for run_rec in exec_data["runs"]:
                entry = {
                    "instance": run_rec["instance"],
                    "run_seconds": run_rec["run_seconds"],
                    "cpu_seconds": run_rec.get("cpu_seconds"),
                    "peak_mib": run_rec.get("peak_mib"),
                    "exit_code": run_rec["exit_code"],
                }
                base = {"instances": checked, "run_seconds": run_rec["run_seconds"],
                        "cpu_seconds": run_rec.get("cpu_seconds"), "exit_code": run_rec["exit_code"],
                        "stderr_tail": run_rec.get("stderr_tail", "")}
                if run_rec.get("error"):
                    final_row = {**base, "status": "infrastructure_error", "detail": run_rec["error"]}
                    break
                if run_rec.get("timed_out"):
                    checked.append({**entry, "status": "timeout"})
                    final_row = {**base, "status": "timeout",
                                 "detail": f"instance {run_rec['instance']}: run.sh timed out"}
                    break
                solution = run_rec.get("solution")
                if solution is None:
                    checked.append({**entry, "status": "no_solution"})
                    final_row = {**base, "status": "run_error" if run_rec["exit_code"] else "no_solution",
                                 "detail": f"instance {run_rec['instance']}: run.sh printed no JSON object",
                                 "stdout_tail": run_rec.get("stdout_tail", "")}
                    break
                verdict, message, metrics = checks[(trial["folder"], run_rec["index"])]
                checked.append({**entry, "status": verdict, "detail": message, **metrics, "solution": solution[:4000]})
                if verdict != "valid":
                    status = "rejected" if verdict == "invalid" else "validator_error"
                    final_row = {**base, "status": status, "detail": f"instance {run_rec['instance']}: {message}",
                                 "solution": solution, "audit": judge.audit(trial["solver"], files, solution)}
                    break
            if final_row is None:
                total_wall = round(sum(c.get("run_seconds") or 0.0 for c in checked), 3)
                cpu_vals = [c["cpu_seconds"] for c in checked if c.get("cpu_seconds") is not None]
                total_cpu = round(sum(cpu_vals), 3) if cpu_vals else None
                final_row = {
                    "status": "accepted",
                    "detail": f"all {len(checked)} instances accepted",
                    "instances": checked,
                    "run_seconds": total_wall,
                    "cpu_seconds": total_cpu,
                    "solution": checked[-1]["solution"] if checked else None,
                    "audit": judge.audit(trial["solver"], files, checked[-1]["solution"]) if checked else None,
                }
            row = {**base_meta, "session": session_rec, **final_row}
        if target != "final":
            row["judged_attempt"] = target
        cli.write_json(verdict_path, row)
        verdicts.append(row)
    return verdicts


def _validate_aspbench_target(work_items, by_id, runner, *, target, jobs=1, memory_mb=2048):
    """Phase 2 for ASP-Bench: run each task's validator inside the clingo_asp sandbox in parallel."""
    to_check = []
    for trial, sub_dir, verdict_path, exec_data in work_items:
        if exec_data.get("status") != "executed":
            continue
        run_rec = exec_data["runs"][0] if exec_data.get("runs") else None
        if run_rec and run_rec.get("solution") is not None:
            to_check.append((trial["folder"], by_id[trial["task"]], run_rec["solution"]))

    def val_run(solver_id, files, script, timeout):
        outcome, _ = runner.run(solver_id, files, script, timeout, memory_mb=memory_mb)
        if outcome.error and not outcome.stderr:
            return judge.Outcome(outcome.code, outcome.stdout, outcome.error, outcome.seconds,
                                 timed_out=outcome.timed_out, error=outcome.error)
        # Strip any runtime warnings preceding multi-line JSON validator output.
        extracted = judge.extract_solution(outcome.stdout)
        if extracted is not None and extracted != outcome.stdout:
            outcome = judge.Outcome(outcome.code, extracted, outcome.stderr, outcome.seconds,
                                    timed_out=outcome.timed_out, error=outcome.error)
        return outcome

    checks = {}  # folder -> (verdict, message)
    if jobs <= 1:
        for folder, task, sol in to_check:
            checks[folder] = aspbench.validate(task, sol, val_run)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            futs = {pool.submit(aspbench.validate, task, sol, val_run): folder
                    for folder, task, sol in to_check}
            done = 0
            for fut in concurrent.futures.as_completed(futs):
                checks[futs[fut]] = fut.result()
                done += 1
                if done % 50 == 0 or done == len(to_check):
                    print(f"[{target}] Phase 2 progress: {done}/{len(to_check)}", flush=True)

    verdicts = []
    for trial, sub_dir, verdict_path, exec_data in work_items:
        base_meta = {key: trial[key] for key in ("id", "folder", "task", "tier", "solver", "arm", "model", "seed")}
        session_rec = trial.get("session")
        if exec_data.get("status") == "no_submission":
            row = {**base_meta, "session": session_rec, "status": "no_submission", "detail": exec_data["detail"]}
        else:
            files = judge.submission_files(sub_dir)
            run_rec = exec_data["runs"][0]
            entry = {
                "instance": run_rec["instance"],
                "run_seconds": run_rec["run_seconds"],
                "cpu_seconds": run_rec.get("cpu_seconds"),
                "peak_mib": run_rec.get("peak_mib"),
                "exit_code": run_rec["exit_code"],
            }
            base = {"run_seconds": run_rec["run_seconds"], "cpu_seconds": run_rec.get("cpu_seconds"),
                    "exit_code": run_rec["exit_code"], "stderr_tail": run_rec.get("stderr_tail", "")}
            if run_rec.get("error"):
                final_row = {**base, "instances": [{**entry, "status": "infrastructure_error"}],
                             "status": "infrastructure_error", "detail": run_rec["error"]}
            elif run_rec.get("timed_out"):
                final_row = {**base, "instances": [{**entry, "status": "timeout"}],
                             "status": "timeout", "detail": "run.sh timed out"}
            elif run_rec.get("solution") is None:
                st = "run_error" if run_rec["exit_code"] else "no_solution"
                final_row = {**base, "instances": [{**entry, "status": "no_solution"}],
                             "status": st, "detail": "run.sh printed no JSON object",
                             "stdout_tail": run_rec.get("stdout_tail", "")}
            else:
                solution = run_rec["solution"]
                verdict, message = checks[trial["folder"]]
                status = {"valid": "accepted", "invalid": "rejected"}.get(verdict, "validator_error")
                final_row = {
                    **base,
                    "instances": [{**entry, "status": verdict, "detail": message, "solution": solution[:4000]}],
                    "status": status,
                    "detail": message,
                    "solution": solution,
                    "audit": judge.audit(trial["solver"], files, solution),
                }
            row = {**base_meta, "session": session_rec, **final_row}
        if target != "final":
            row["judged_attempt"] = target
        cli.write_json(verdict_path, row)
        verdicts.append(row)
    return verdicts


def build_experiment1_summary(run_folder):
    """Combine `verdict.json` (multi-shot final) and `verdict_attempt_01.json` (1-shot) into a unified summary."""
    run_folder = Path(run_folder)
    final_rows = [json.loads(p.read_text(encoding="utf-8"))
                  for p in sorted((run_folder / "trials").glob("*/verdict.json"))]
    att1_by_folder = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
                      for p in sorted((run_folder / "trials").glob("*/verdict_attempt_01.json"))}
    cells = {}
    for row in final_rows:
        key = (row["solver"], row["arm"], row["model"], row["tier"])
        cell = cells.setdefault(key, {
            "trials": 0, "final_accepted": 0, "shown_accepted": 0, "shown_total": 0,
            "attempt1_accepted": 0, "attempt1_judged": 0, "attempt1_runnable": 0,
            "skill_used": 0, "flagged": 0, "outside": 0,
            "attempts": [], "wall_seconds": [], "cpu_seconds": [], "subopt_gaps": [],
            "output_tokens": 0, "cache_read_tokens": 0, "statuses": {},
        })
        cell["trials"] += 1
        accepted = row["status"] == "accepted"
        cell["final_accepted"] += accepted
        cell["statuses"][row["status"]] = cell["statuses"].get(row["status"], 0) + 1
        insts = row.get("instances") or []
        if insts:
            cell["shown_total"] += 1
            cell["shown_accepted"] += insts[0].get("status") == "valid"
            for inst in insts:
                if inst.get("status") == "invalid" and "suboptimal_solution" in (inst.get("detail") or ""):
                    gap = cli._optimality_gap(inst)
                    if gap is not None:
                        cell["subopt_gaps"].append(gap)
        if row.get("run_seconds") is not None:
            cell["wall_seconds"].append(row["run_seconds"])
        if row.get("cpu_seconds") is not None:
            cell["cpu_seconds"].append(row["cpu_seconds"])
        sess = row.get("session") or {}
        usage = (sess.get("result") or {}).get("usage") or {}
        cell["attempts"].append(sess.get("modelling_attempts") or 0)
        cell["attempt1_runnable"] += bool(sess.get("attempt_1_runnable"))
        cell["skill_used"] += bool(sess.get("skill_used"))
        cell["outside"] += bool(sess.get("outside_paths"))
        checks = row.get("audit") or {}
        cell["flagged"] += accepted and (checks.get("solution_in_files") or not checks.get("mentions_solver", True))
        cell["output_tokens"] += usage.get("output_tokens") or 0
        cell["cache_read_tokens"] += usage.get("cache_read_input_tokens") or 0
        if row["folder"] in att1_by_folder:
            cell["attempt1_judged"] += 1
            cell["attempt1_accepted"] += att1_by_folder[row["folder"]]["status"] == "accepted"

    table = []
    for (solver_id, arm, model, tier), c in sorted(cells.items()):
        n = c["trials"] or 1
        table.append({
            "solver": solver_id, "arm": arm, "model": model, "tier": tier,
            "trials": c["trials"],
            "final_accepted": c["final_accepted"], "final_rate": round(c["final_accepted"] / n, 4),
            "shown_accepted": c["shown_accepted"], "shown_total": c["shown_total"],
            "shown_rate": round(c["shown_accepted"] / c["shown_total"], 4) if c["shown_total"] else None,
            "attempt1_accepted": c["attempt1_accepted"], "attempt1_judged": c["attempt1_judged"],
            "attempt1_rate": round(c["attempt1_accepted"] / c["attempt1_judged"], 4) if c["attempt1_judged"] else None,
            "attempt1_runnable": c["attempt1_runnable"], "attempt1_runnable_rate": round(c["attempt1_runnable"] / n, 4),
            "mean_attempts": round(statistics.mean(c["attempts"]), 2) if c["attempts"] else 0.0,
            "median_attempts": round(statistics.median(c["attempts"]), 2) if c["attempts"] else 0.0,
            "median_wall_s": round(statistics.median(c["wall_seconds"]), 3) if c["wall_seconds"] else None,
            "median_cpu_s": round(statistics.median(c["cpu_seconds"]), 3) if c["cpu_seconds"] else None,
            "suboptimal_count": len(c["subopt_gaps"]),
            "mean_suboptimal_rel_gap": round(statistics.mean(c["subopt_gaps"]), 4) if c["subopt_gaps"] else None,
            "skill_used": c["skill_used"], "flagged": c["flagged"], "outside": c["outside"],
            "mean_output_tokens": round(c["output_tokens"] / n, 1),
            "mean_cache_read_tokens": round(c["cache_read_tokens"] / n, 1),
            "statuses": c["statuses"],
        })
    summary = {"run_folder": str(run_folder), "cells": table}
    cli.write_json(run_folder / "experiment1_summary.json", summary)
    return summary


def judge_run(run_folder, *, data=None, target="both", jobs=1, reference_threads=4, runner=None,
              status_filter=None, force=False, force_exec=False):
    """Run two-phase judging on `run_folder` for `target` in ('final', 'attempt_01', 'both')."""
    run_folder = Path(run_folder).resolve()
    manifest = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))
    config = manifest["config"]
    bench_name = config["benchmark"]
    if bench_name not in (dcpbench.NAME, aspbench.NAME):
        raise SystemExit(f"himec_judge supports {dcpbench.NAME!r} and {aspbench.NAME!r}, got {bench_name!r}")
    data_path = cli._resolve_data_path(data or manifest["data"])
    if bench_name == dcpbench.NAME:
        by_id = {task.id: task for task in dcpbench.tasks(data_path, dcpbench.TIERS)}
    else:
        by_id = {task.id: task for task in aspbench.tasks(data_path, aspbench.TIERS)}
    runner = runner or EngineRunner()
    targets = ("final", "attempt_01") if target == "both" else (target,)

    for tgt in targets:
        pending = []
        for base_verdict in sorted((run_folder / "trials").glob("*/verdict.json")):
            trial = json.loads(base_verdict.read_text(encoding="utf-8"))
            sub_dir, out_path, cache_path = _target_paths(base_verdict.parent, tgt)
            if not force and out_path.is_file():
                existing = json.loads(out_path.read_text(encoding="utf-8"))
                if status_filter is not None:
                    if existing["status"] not in status_filter:
                        continue
                elif existing["status"] != "pending_judge":
                    continue
            pending.append((trial, sub_dir, out_path, cache_path))

        print(f"[{tgt}] Phase 1: executing {len(pending)} submissions with {jobs} worker(s)...", flush=True)
        executed = []
        if jobs <= 1:
            for trial, sub_dir, out_path, cache_path in pending:
                exec_data = _execute_trial(trial, by_id[trial["task"]], sub_dir, cache_path, runner,
                                           timeout=config["run_timeout"], memory_mb=config["memory_mb"],
                                           benchmark_name=bench_name, force_exec=force_exec)
                executed.append((trial, sub_dir, out_path, exec_data))
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
                futs = {pool.submit(_execute_trial, trial, by_id[trial["task"]], sub_dir, cache_path, runner,
                                    timeout=config["run_timeout"], memory_mb=config["memory_mb"],
                                    benchmark_name=bench_name, force_exec=force_exec): (trial, sub_dir, out_path)
                        for trial, sub_dir, out_path, cache_path in pending}
                done = 0
                for fut in concurrent.futures.as_completed(futs):
                    trial, sub_dir, out_path = futs[fut]
                    exec_data = fut.result()
                    executed.append((trial, sub_dir, out_path, exec_data))
                    done += 1
                    if done % 25 == 0 or done == len(pending):
                        print(f"[{tgt}] Phase 1 progress: {done}/{len(pending)}", flush=True)

        if bench_name == dcpbench.NAME:
            print(f"[{tgt}] Phase 2: validating {len(executed)} trials with {reference_threads} reference thread(s)...",
                  flush=True)
            _validate_target(executed, by_id, target=tgt, reference_threads=reference_threads)
        else:
            print(f"[{tgt}] Phase 2: validating {len(executed)} ASP-Bench trials with {jobs} worker(s)...",
                  flush=True)
            _validate_aspbench_target(executed, by_id, runner, target=tgt, jobs=jobs,
                                      memory_mb=config["memory_mb"])
        vfile = "verdict.json" if tgt == "final" else f"verdict_{tgt}.json"
        cli.command_report(argparse.Namespace(work_root=str(run_folder.parent), run_id=run_folder.name,
                                              verdict_file=vfile))

    summary = build_experiment1_summary(run_folder)
    print(f"\nCombined Experiment 1 summary written to {run_folder / 'experiment1_summary.json'}")
    print(f"{'solver':<16}{'arm':<13}{'final':>9}{'shown':>9}{'att1':>9}{'att1-run':>10}{'att(med)':>9}{'wall(s)':>9}{'gap':>8}")
    for cell in summary["cells"]:
        att1_s = f"{cell['attempt1_accepted']}/{cell['attempt1_judged']}" if cell["attempt1_judged"] else "-"
        shown_s = f"{cell['shown_accepted']}/{cell['shown_total']}" if cell["shown_total"] else "-"
        wall_s = f"{cell['median_wall_s']:.2f}" if cell["median_wall_s"] is not None else "-"
        gap_s = f"{cell['mean_suboptimal_rel_gap']:.3f}" if cell["mean_suboptimal_rel_gap"] is not None else "-"
        print(f"{cell['solver']:<16}{cell['arm']:<13}"
              f"{cell['final_accepted']:>4}/{cell['trials']:<4}"
              f"{shown_s:>9}{att1_s:>9}"
              f"{cell['attempt1_runnable']:>5}/{cell['trials']:<4}"
              f"{cell['median_attempts']:>9.1f}{wall_s:>9}{gap_s:>8}")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m external_eval.himec_judge",
                                     description="Two-phase pinned-core judging (Apptainer+runlimit) or local engine")
    parser.add_argument("--work-root", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--data", help="path to bench/dataset (defaults to manifest data path)")
    parser.add_argument("--target", default="both", choices=TARGETS,
                        help="final (workspace/submission), attempt_01 (1-shot), or both")
    parser.add_argument("--jobs", type=int, default=20, help="parallel pinned-core container workers")
    parser.add_argument("--reference-threads", type=int, default=4, help="parallel reference validation threads")
    parser.add_argument("--backend", default="auto", choices=("auto", "runlimit", "engine"),
                        help="runlimit (sortie Apptainer+runlimit), engine (evaluation.engine), or auto")
    parser.add_argument("--apptainer", default=os.environ.get("DCP_APPTAINER", "apptainer"))
    parser.add_argument("--images", default=os.environ.get("DCP_APPTAINER_IMAGES", "images"))
    parser.add_argument("--ids", default=None, help="optional directory of .id files (DCP-Runner convention)")
    parser.add_argument("--tag-images", default=None, help="optional image tag suffix (DCP-Runner convention)")
    parser.add_argument("--pool", default=os.environ.get("DCP_TASKSET"), help="CPU pool for runlimit, e.g. '0-19'")
    parser.add_argument("--dcp-runner-src", default=None, help="path to DCP-Runner/src if sortie is not on PYTHONPATH")
    parser.add_argument("--status", help="only re-judge trials with these statuses (comma-separated)")
    parser.add_argument("--force", action="store_true", help="re-judge all trials even if already judged")
    parser.add_argument("--force-exec", action="store_true", help="re-run containers ignoring cached runs_*.json")
    args = parser.parse_args(argv)

    run_folder = Path(args.work_root).resolve() / args.run_id
    manifest = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))
    mem_mb = manifest["config"]["memory_mb"]

    backend = args.backend
    if backend == "auto":
        backend = "runlimit" if os.name != "nt" else "engine"
    if backend == "runlimit":
        runner = RunlimitRunner(jobs=args.jobs, apptainer=args.apptainer, images=args.images, ids=args.ids,
                                tag=args.tag_images, pool=args.pool, mem_mb=mem_mb,
                                dcp_runner_src=args.dcp_runner_src)
    else:
        runner = EngineRunner()

    status_filter = set(args.status.split(",")) if args.status else None
    judge_run(run_folder, data=args.data, target=args.target, jobs=args.jobs,
              reference_threads=args.reference_threads, runner=runner,
              status_filter=status_filter, force=args.force, force_exec=args.force_exec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
