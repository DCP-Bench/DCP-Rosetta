"""python -m external_eval: run, judge, report, selftest, and the agent's own exec.

A run is a folder `<work-root>/<run-id>/` with `manifest.json` and one folder per trial under
`trials/`: the workspace the agent worked in, its transcript, `attempts/`, and `verdict.json`.
A trial with a verdict is never run again, so an interrupted run resumes where it stopped.
"""
import argparse
import concurrent.futures
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from evaluation.results import EvaluationError
from generation.skills import integration_skill

from . import aspbench, cards, dcpbench, harnesses, judge, lpcp, workspace

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = {aspbench.NAME: aspbench, dcpbench.NAME: dcpbench, lpcp.NAME: lpcp}
ARMS = ("no-skill", "skill", "card-mwe", "card-api", "card-mwe-api", "card-mwe-api-mod")
ARM_SHORT = {"no-skill": "ns", "skill": "sk", "card-mwe": "mwe", "card-api": "api", "card-mwe-api": "mweapi", "card-mwe-api-mod": "mweapimod"}
DEFAULT_MAX_ATTEMPTS = 20
ATTEMPTS_DIR_ENV = "DCP_EXTERNAL_ATTEMPTS_DIR"
MAX_ATTEMPTS_ENV = "DCP_EXTERNAL_MAX_ATTEMPTS"
INSTANCE_FILE = "instance.json"  # name of the instance file run.sh receives, in tests and when judged
# (a benchmark module may name its own, as lpcp does with instance.in)
EXEC_COULD_NOT_START = "The container could not be started: "   # what ./run-submission prints
EXEC_INFRASTRUCTURE = EXEC_COULD_NOT_START + "infrastructure_error"
# Summed per cell from each session's own count. A cost is left to the reader: a CLI that
# does not know a model prices it with a fallback, so its total_cost_usd is not reported.
TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def csv(text):
    return [part.strip() for part in text.split(",") if part.strip()]


def slug(text):
    return "".join(c if c.isalnum() or c in "-." else "-" for c in text)


def _trim(text, limit):
    """Trim a hyphen-separated slug to at most `limit` chars without cutting mid-word when possible."""
    if len(text) <= limit:
        return text
    out = ""
    for part in text.split("-"):
        candidate = f"{out}-{part}" if out else part
        if len(candidate) > limit:
            break
        out = candidate
    return out or text[:limit]


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def skill_of(solver_id):
    """The solver skill of an integration as (path, digest of its files)."""
    relative, _ = integration_skill(ROOT, solver_id)
    if relative is None:
        raise SystemExit(f"{solver_id} has no single solver skill under solvers/")
    digest = hashlib.sha256()
    for path in sorted((ROOT / relative).rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(path.relative_to(ROOT / relative).as_posix().encode() + b"\0" + path.read_bytes())
    return ROOT / relative, digest.hexdigest()


def arm_skill_spec(solver_id, arm):
    """Return `(skill_dir, skill_files)` to stage for `(solver_id, arm)`."""
    if arm == "no-skill":
        return None, None
    if arm == "skill":
        return skill_of(solver_id)[0], None
    if arm in cards.CARD_ARMS:
        skill_name = skill_of(solver_id)[0].name
        solver_name = judge.solver(solver_id)["name"]
        try:
            rendered = cards.render_skill_md(solver_id, arm, skill_name=skill_name, solver_name=solver_name)
        except (FileNotFoundError, ValueError) as error:
            raise SystemExit(str(error)) from None
        return None, {f"{skill_name}/SKILL.md": rendered}
    raise SystemExit(f"Unknown arm: {arm}")


def _bench_commit():
    """The commit SHA of the `bench/` submodule, or None if unavailable."""
    bench_dir = ROOT / "bench"
    if bench_dir.exists():
        res = subprocess.run(["git", "-C", str(bench_dir), "rev-parse", "HEAD"], capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    res = subprocess.run(["git", "rev-parse", "HEAD:bench"], cwd=ROOT, capture_output=True, text=True)
    return res.stdout.strip() if res.returncode == 0 and res.stdout.strip() else None


def _portable_data_path(data):
    """Store paths inside ROOT as relative POSIX paths so runs copy cleanly from Windows to Linux."""
    resolved = Path(data).resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _resolve_data_path(data):
    path = Path(data)
    return path if path.is_absolute() else (ROOT / path)


# ---- Planning ---------------------------------------------------------------------------

def select(tasks, tiers, limit, sample_seed, named, order="name"):
    """The tasks of a run: those named, else `limit` per tier in a fixed pseudo-random order.
    `order='name'` sorts each tier alphabetically; `order='hash'` keeps the deterministic
    hash-shuffled order so any completed prefix is an unbiased sample of the tier."""
    if named:
        by_id = {task.id: task for task in tasks}
        missing = [name for name in named if name not in by_id]
        if missing:
            raise SystemExit(f"Unknown tasks: {', '.join(missing)}")
        return [by_id[name] for name in named]
    chosen = []
    for tier in tiers:
        ranked = sorted((task for task in tasks if task.tier == tier),
                        key=lambda task: hashlib.sha256(f"{sample_seed}:{task.id}".encode()).hexdigest())
        picked = ranked[:limit] if limit else ranked
        chosen += picked if order == "hash" else sorted(picked, key=lambda task: task.id)
    return chosen


def plan(tasks, solvers, arms, models, seeds):
    """One trial per task, solver, arm, model and seed (ordered task -> solver -> arm so any
    pause leaves complete paired data for finished problems). `folder` uses consistent `-`
    separators and word-boundary truncation to stay clean and well below Windows' 260-char limit."""
    trials = []
    for task in tasks:
        for solver_id in solvers:
            for arm in arms:
                for model in models:
                    for seed in range(1, seeds + 1):
                        name = f"{task.id.replace('/', '-')}__{solver_id}__{arm}__{slug(model)}__s{seed}"
                        task_part = _trim(slug(task.id.replace("/", "-")), 28)
                        solver_part = slug(solver_id)[:16]
                        model_part = _trim(slug(model), 12)
                        short = (f"{task_part}-{solver_part}-{ARM_SHORT[arm]}"
                                 f"-{model_part}-s{seed}-{hashlib.sha256(name.encode()).hexdigest()[:6]}")
                        trials.append({"id": name, "folder": short, "task": task.id, "tier": task.tier,
                                       "solver": solver_id, "arm": arm, "model": model, "seed": seed})
    return trials


def longest_path(run_folder, trials, skill_folder):
    """The longest path a run will create: a skill/card file inside a workspace or an attempt snapshot."""
    longest = 0
    for trial in trials:
        trial_root = run_folder / "trials" / trial["folder"]
        # Reserve room for submission files and attempt snapshots under the trial folder.
        longest = max(longest, len(str(trial_root / "attempts" / "attempt_20" / "submission_model.py")))
    for solver_id in {trial["solver"] for trial in trials if trial["arm"] == "skill"}:
        skill = skill_of(solver_id)[0]
        deepest = max(len(path.relative_to(skill.parent).as_posix()) for path in skill.rglob("*") if path.is_file())
        folder = max((trial["folder"] for trial in trials if trial["solver"] == solver_id and trial["arm"] == "skill"),
                     key=len)
        longest = max(longest, len(str(run_folder / "trials" / folder / "workspace" / skill_folder)) + 1 + deepest)
    for solver_id in {trial["solver"] for trial in trials if trial["arm"] in cards.CARD_ARMS}:
        skill_name = skill_of(solver_id)[0].name
        deepest = len(f"{skill_name}/SKILL.md")
        folder = max((trial["folder"] for trial in trials
                      if trial["solver"] == solver_id and trial["arm"] in cards.CARD_ARMS), key=len)
        longest = max(longest, len(str(run_folder / "trials" / folder / "workspace" / skill_folder)) + 1 + deepest)
    return longest


# ---- One trial --------------------------------------------------------------------------

def stop_tree(process):
    """Stop a session and what it started; killing the CLI alone leaves its children."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def read_attempts_log(attempts_dir):
    """Read `attempts/attempts.jsonl` (if present) into a list of dicts."""
    log_path = Path(attempts_dir) / "attempts.jsonl"
    if not log_path.is_file():
        return []
    entries = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    return entries


def session(harness, model, text, folder, trial_folder, timeout, extra, *, max_attempts=DEFAULT_MAX_ATTEMPTS):
    """Run one headless session in `folder` and return what its transcript shows."""
    attempts_dir = trial_folder / "attempts"
    environment = {
        **harness.environment(os.environ),
        **workspace.session_variables(sys.executable, ROOT, attempts_dir=attempts_dir, max_attempts=max_attempts),
    }
    started = time.monotonic()
    with open(trial_folder / "transcript.jsonl", "wb") as out, open(trial_folder / "harness.stderr", "wb") as err:
        process = subprocess.Popen(harness.command(model, extra), cwd=folder, stdin=subprocess.PIPE, stdout=out,
                                   stderr=err, env=environment, start_new_session=os.name != "nt")
        timed_out = False
        try:
            process.stdin.write(text.encode("utf-8"))
            process.stdin.close()
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            stop_tree(process)
        except BrokenPipeError:
            process.wait()
    transcript = (trial_folder / "transcript.jsonl").read_text(encoding="utf-8", errors="replace")
    attempts = read_attempts_log(attempts_dir)
    first_runnable = bool(
        attempts and attempts[0].get("exit_code") == 0 and not attempts[0].get("timed_out")
        and not attempts[0].get("error") and attempts[0].get("has_json_solution")
    )
    compact_log = [{k: entry.get(k) for k in ("attempt", "exit_code", "seconds", "timed_out", "has_json_solution")}
                   for entry in attempts]
    return {"exit_code": process.returncode, "seconds": round(time.monotonic() - started, 1),
            "timed_out": timed_out, "modelling_attempts": len(attempts),
            "attempt_1_runnable": first_runnable, "attempt_log": compact_log,
            **harness.summary(transcript, folder)}


def hold_run_lock(run_folder):
    """Keep one runner per run: two at once rename each other's trial folders and judge the
    wrong submissions. The lock is the operating system's, so it goes when the process does,
    however it ends. Returns the open file that holds it."""
    handle = open(run_folder / "runner.lock", "a+")
    try:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise SystemExit(f"Another runner is working on {run_folder}. No session was started.") from None
    return handle


def untestable(folder):
    """Why the agent could not test, if its ./run-submission could not start a container.
    It then hands in code it never ran, through no fault of its own, and so would every
    later session: in 2026-11 a sandbox grant labelled the repository Low integrity mid-run,
    and Docker Desktop refuses a Python started from it."""
    path = folder / "transcript.jsonl"
    if path.is_file() and EXEC_INFRASTRUCTURE in path.read_text(encoding="utf-8", errors="replace"):
        return "./run-submission could not start a container (infrastructure_error); see transcript.jsonl"
    return None


def run_trial(trial, config, benchmark, tasks, run_folder, stop, *, skip_judge=False):
    """Run and (unless `skip_judge`) judge one trial, or return its verdict if it has one.
    `stop` is set by the first session that never reached the model, and no trial starts after that."""
    folder = run_folder / "trials" / trial["folder"]
    if (folder / "verdict.json").is_file():
        return json.loads((folder / "verdict.json").read_text(encoding="utf-8"))
    if stop.is_set():
        return {**trial, "status": "not_started"}
    if folder.exists():  # interrupted before its verdict: keep what is there, start again
        folder.rename(folder.with_name(f"{folder.name}.interrupted-{int(time.time())}"))
    folder.mkdir(parents=True)
    task, solver_id = tasks[trial["task"]], trial["solver"]
    skill, skill_files = arm_skill_spec(solver_id, trial["arm"])
    reference = config["harness"] == harnesses.REFERENCE
    skill_folder = ".claude/skills" if reference else harnesses.HARNESSES[config["harness"]].skill_folder
    extra = benchmark.workspace_files(task) if hasattr(benchmark, "workspace_files") else {}
    instance_file = getattr(benchmark, "INSTANCE_FILE", INSTANCE_FILE)
    output = getattr(benchmark, "OUTPUT", "json")
    space = workspace.build(folder / "workspace", statement=benchmark.statement(task, config["examples"]),
                            solver_id=solver_id, skill=skill, skill_folder=skill_folder,
                            run_timeout=config["run_timeout"], memory_mb=config["memory_mb"],
                            files=extra, instance=instance_file if instance_file in extra else None,
                            output=output, skill_files=skill_files)
    if reference:
        for name, data in benchmark.reference_submission(task).items():
            path = space / "submission" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        record = {"harness": harnesses.REFERENCE}
    else:
        harness = harnesses.HARNESSES[config["harness"]]
        record = session(harness, trial["model"], workspace.prompt(judge.solver(solver_id), config["run_timeout"],
                                                                   output, allow_probing=config.get("allow_probing", False)),
                         space, folder, config["agent_timeout"], config["harness_args"],
                         max_attempts=config.get("max_attempts", DEFAULT_MAX_ATTEMPTS))
        if problem := harness.failure(record) or untestable(folder):
            # No verdict: the model never ran, or could not test, so the trial is still owed and
            # runs again on resume. A login, a usage limit or a broken engine fails every trial
            # alike, so no further one starts.
            stop.set()
            row = {**trial, "session": record, "status": "harness_error", "detail": problem}
            write_json(folder / "harness_error.json", row)
            return row
    if skip_judge:
        row = {**trial, "session": record, "status": "pending_judge", "detail": "judging skipped (--skip-judge)"}
        write_json(folder / "verdict.json", row)
        return row
    verdict = judge.judge(benchmark, task, solver_id, space / "submission", timeout=config["run_timeout"],
                          memory_mb=config["memory_mb"])
    row = {**trial, "session": record, **verdict}
    write_json(folder / "verdict.json", row)
    return row


# ---- Commands ---------------------------------------------------------------------------

def _solver_manifest(solver_id, image_id, arms):
    skill_path, skill_sha = skill_of(solver_id)
    entry = {"image": image_id, "skill": skill_path.relative_to(ROOT).as_posix(), "skill_sha256": skill_sha}
    if any(arm in cards.CARD_ARMS for arm in arms):
        try:
            cpath, raw_sha, per_arm = cards.card_digests(
                solver_id, arms, skill_name=skill_path.name, solver_name=judge.solver(solver_id)["name"]
            )
        except (FileNotFoundError, ValueError) as error:
            raise SystemExit(str(error)) from None
        entry["card"] = cpath.relative_to(ROOT).as_posix()
        entry["card_sha256"] = raw_sha
        entry["arm_sha256"] = per_arm
    return entry


def command_run(args):
    benchmark = BENCHMARKS[args.benchmark]
    tiers, solvers, arms, models = csv(args.tiers), csv(args.solvers), csv(args.arms), csv(args.models)
    for solver_id in solvers:
        judge.solver(solver_id)
    if set(arms) - set(ARMS):
        raise SystemExit(f"Arms are {', '.join(ARMS)}")
    # Validate cards upfront before spending any tokens.
    for solver_id in solvers:
        for arm in arms:
            arm_skill_spec(solver_id, arm)
    reference = args.harness == harnesses.REFERENCE
    if reference:
        models = [harnesses.REFERENCE]
    elif args.harness not in harnesses.HARNESSES:
        raise SystemExit(f"Harnesses: {', '.join([*harnesses.HARNESSES, harnesses.REFERENCE])}")
    all_tasks = benchmark.tasks(args.data, tiers)
    chosen = select(all_tasks, tiers, args.limit, args.sample_seed, csv(args.tasks or ""), order=args.task_order)
    trials = plan(chosen, solvers, arms, models, args.seeds)
    config = {"benchmark": args.benchmark, "examples": args.examples, "harness": args.harness, "models": models,
              "solvers": solvers, "arms": arms, "seeds": args.seeds, "tasks": [task.id for task in chosen],
              "agent_timeout": args.agent_timeout, "run_timeout": args.run_timeout, "memory_mb": args.memory_mb,
              "max_attempts": args.max_attempts, "harness_args": args.harness_arg,
              "prompt_sha256": hashlib.sha256(
                  workspace.prompt_template(allow_probing=args.allow_probing).encode()
              ).hexdigest()}
    if args.allow_probing:
        config["allow_probing"] = True
    if getattr(benchmark, "OUTPUT", "json") != "json":
        config["output"] = benchmark.OUTPUT
    if args.dry_run:
        print(f"{len(trials)} trials: {len(chosen)} tasks x {len(solvers)} solvers x {len(arms)} arms x "
              f"{len(models)} models x {args.seeds} seeds")
        for trial in trials[:8]:
            print(" ", trial["id"])
        if not reference:
            print("command:", " ".join(harnesses.HARNESSES[args.harness].command(models[0], args.harness_arg)))
            print("prompt:\n" + workspace.prompt(judge.solver(solvers[0]), args.run_timeout,
                                                  getattr(benchmark, "OUTPUT", "json"),
                                                  allow_probing=args.allow_probing))
        return 0
    run_folder = Path(args.work_root).resolve() / args.run_id
    inherited = workspace.inherited_instructions(run_folder)
    if inherited and not reference and not args.allow_inherited_instructions:
        raise SystemExit("A session under this work root would read instructions that are not part of the "
                         f"trial:\n  " + "\n  ".join(inherited) + "\nUse a --work-root outside any repository.")
    skill_folder = ".claude/skills" if reference else harnesses.HARNESSES[args.harness].skill_folder
    if os.name == "nt" and (length := longest_path(run_folder, trials, skill_folder)) > 250:
        raise SystemExit(f"The longest path of this run would have {length} characters and Windows stops at 260. "
                         "Use a shorter --work-root or --run-id.")
    needed_images = set(solvers)
    if not args.skip_judge and benchmark.VALIDATOR_IMAGE is not None:
        needed_images.add(benchmark.VALIDATOR_IMAGE)
    try:  # every image the run needs, before any session spends usage
        images = {solver_id: judge._image(solver_id)[1] for solver_id in needed_images}
    except EvaluationError as error:
        raise SystemExit(f"No session was started. {error.detail}") from None
    run_folder.mkdir(parents=True, exist_ok=True)
    lock = hold_run_lock(run_folder)
    try:
        manifest = run_folder / "manifest.json"
        if manifest.is_file():
            if json.loads(manifest.read_text(encoding="utf-8"))["config"] != config:
                raise SystemExit(f"{manifest} was written with other settings; use a new --run-id")
        else:
            commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
            write_json(manifest, {
                "config": config, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "commit": commit,
                "bench_commit": _bench_commit(),
                "data": _portable_data_path(args.data),
                "harness_version": None if reference else harnesses.HARNESSES[args.harness].version(),
                "solvers": {solver_id: _solver_manifest(solver_id, images[solver_id], arms) for solver_id in solvers}})
        by_id = {task.id: task for task in all_tasks}
        done, stopped, stop = 0, None, threading.Event()
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = [pool.submit(run_trial, trial, config, benchmark, by_id, run_folder, stop,
                                   skip_judge=args.skip_judge) for trial in trials]
            for future in concurrent.futures.as_completed(futures):
                row = future.result()
                if row["status"] == "not_started":
                    continue
                done += 1
                print(f"[{done}/{len(trials)}] {row['status']:<14} {row['id']}", flush=True)
                if row["status"] == "harness_error":
                    stopped = stopped or row["detail"]
        command_report(args)
        if stopped:
            print(f"\nStopped: a session never reached the model ({stopped}). Trials without a verdict run again "
                  "when the same command is repeated.")
            return 2
        return 0
    finally:
        lock.close()


def _normalize_attempt_name(value):
    text = str(value).strip()
    if text.isdigit():
        return f"attempt_{int(text):02d}"
    return text


def command_judge(args):
    """Judge every trial of a run again from its workspace (or a snapshotted attempt), keeping its session record."""
    run_folder = Path(args.work_root).resolve() / args.run_id
    manifest = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))
    config, benchmark = manifest["config"], BENCHMARKS[manifest["config"]["benchmark"]]
    data_path = _resolve_data_path(args.data or manifest["data"])
    tiers = getattr(benchmark, "TIERS", None)
    all_tasks = benchmark.tasks(data_path, tiers) if tiers else benchmark.tasks(data_path)
    by_id = {task.id: task for task in all_tasks}
    attempt_name = _normalize_attempt_name(args.attempt) if getattr(args, "attempt", None) else None
    verdict_filename = f"verdict_{attempt_name}.json" if attempt_name else "verdict.json"
    statuses = set(args.status.split(",")) if getattr(args, "status", None) else None
    not_accepted = getattr(args, "not_accepted", False)

    work = []
    for base_path in sorted((run_folder / "trials").glob("*/verdict.json")):
        base_row = json.loads(base_path.read_text(encoding="utf-8"))
        out_path = base_path.parent / verdict_filename
        current_row = json.loads(out_path.read_text(encoding="utf-8")) if out_path.is_file() else None
        if not_accepted and current_row and current_row["status"] == "accepted":
            continue
        if statuses is not None:
            if current_row is None:
                if attempt_name is None:
                    continue
            elif current_row["status"] not in statuses:
                continue
        sub_dir = (base_path.parent / "attempts" / attempt_name) if attempt_name else (base_path.parent / "workspace" / "submission")
        work.append((base_row, sub_dir, out_path))

    def judge_one(item):
        row, sub_dir, out_path = item
        trial = {key: row[key] for key in ("id", "folder", "task", "tier", "solver", "arm", "model", "seed")}
        verdict = judge.judge(benchmark, by_id[row["task"]], row["solver"], sub_dir,
                              timeout=config["run_timeout"], memory_mb=config["memory_mb"])
        result = {**trial, "session": row.get("session"), **verdict}
        if attempt_name:
            result["judged_attempt"] = attempt_name
        write_json(out_path, result)
        return result

    jobs = max(1, getattr(args, "jobs", 1))
    if jobs == 1:
        for item in work:
            result = judge_one(item)
            print(f"{result['status']:<14} {result['id']}", flush=True)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            for result in pool.map(judge_one, work):
                print(f"{result['status']:<14} {result['id']}", flush=True)
    report_args = argparse.Namespace(work_root=args.work_root, run_id=args.run_id, verdict_file=verdict_filename)
    return command_report(report_args)


def wilson(passed, total, z=1.96):
    """The 95% Wilson interval of a pass rate, as two fractions."""
    if not total:
        return 0.0, 0.0
    rate, spread = passed / total, z * z / total
    centre = (rate + spread / 2) / (1 + spread)
    half = z * math.sqrt(rate * (1 - rate) / total + spread / (4 * total)) / (1 + spread)
    return max(0.0, centre - half), min(1.0, centre + half)


def _optimality_gap(instance_row):
    """Relative optimality gap `(>= 0)` for a feasible suboptimal instance, or None."""
    opt = instance_row.get("reference_optimum")
    cand = instance_row.get("candidate_objective")
    sense = instance_row.get("objective_sense")
    if opt is None or cand is None or sense not in ("minimize", "maximize"):
        return None
    diff = (cand - opt) if sense == "minimize" else (opt - cand)
    if opt == 0:
        return float(abs(diff))
    return abs(diff) / abs(opt)


def summarise(rows):
    """Pass rates per solver, arm, model and tier, and the paired comparison of the arms."""
    cells, pairs = {}, {}
    for row in rows:
        key = (row["solver"], row["arm"], row["model"], row["tier"])
        cell = cells.setdefault(key, {
            "trials": 0, "accepted": 0, "shown_accepted": 0, "shown_total": 0,
            "flagged": 0, "skill_used": 0, "outside": 0,
            "statuses": {}, "turns": 0, "modelling_attempts": 0, "attempt_1_runnable": 0,
            "session_seconds": 0.0, "run_seconds": 0.0,
            "suboptimal_instances": 0, "suboptimal_rel_gap_sum": 0.0,
            "tokens": {name: 0 for name in TOKEN_FIELDS},
        })
        session_rec = row.get("session") or {}
        result = session_rec.get("result") or {}
        cell["turns"] += result.get("num_turns") or 0
        cell["modelling_attempts"] += session_rec.get("modelling_attempts") or 0
        cell["attempt_1_runnable"] += bool(session_rec.get("attempt_1_runnable"))
        cell["session_seconds"] = round(cell["session_seconds"] + (session_rec.get("seconds") or 0), 1)
        cell["run_seconds"] = round(cell["run_seconds"] + (row.get("run_seconds") or 0.0), 2)
        for name in TOKEN_FIELDS:
            cell["tokens"][name] += (result.get("usage") or {}).get(name) or 0
        accepted = row["status"] == "accepted"
        cell["trials"] += 1
        cell["accepted"] += accepted
        insts = row.get("instances") or []
        if insts:
            cell["shown_total"] += 1
            cell["shown_accepted"] += insts[0].get("status") == "valid"
            for inst in insts:
                if inst.get("status") == "invalid" and "suboptimal_solution" in (inst.get("detail") or ""):
                    gap = _optimality_gap(inst)
                    if gap is not None:
                        cell["suboptimal_instances"] += 1
                        cell["suboptimal_rel_gap_sum"] += gap
        cell["statuses"][row["status"]] = cell["statuses"].get(row["status"], 0) + 1
        checks = row.get("audit") or {}
        cell["flagged"] += accepted and (checks.get("solution_in_files") or not checks.get("mentions_solver", True))
        cell["skill_used"] += bool(session_rec.get("skill_used"))
        cell["outside"] += bool(session_rec.get("outside_paths"))
        pairs.setdefault((row["solver"], row["model"], row["tier"], row["task"], row["seed"]), {})[row["arm"]] = accepted
    table = []
    for (solver_id, arm, model, tier), cell in sorted(cells.items()):
        low, high = wilson(cell["accepted"], cell["trials"])
        sub_n = cell.pop("suboptimal_instances")
        sub_sum = cell.pop("suboptimal_rel_gap_sum")
        entry = {"solver": solver_id, "arm": arm, "model": model, "tier": tier, **cell,
                 "rate": round(cell["accepted"] / cell["trials"], 4), "ci95": [round(low, 4), round(high, 4)],
                 "shown_rate": round(cell["shown_accepted"] / cell["shown_total"], 4) if cell["shown_total"] else None,
                 "suboptimal_count": sub_n,
                 "mean_suboptimal_rel_gap": round(sub_sum / sub_n, 4) if sub_n else None}
        table.append(entry)
    paired = {}
    paired_arms = {}
    for (solver_id, model, tier, _, _), arms in pairs.items():
        if {"skill", "no-skill"}.issubset(arms):
            counts = paired.setdefault((solver_id, model, tier), {"both": 0, "skill_only": 0, "no_skill_only": 0, "neither": 0})
            counts[{(True, True): "both", (True, False): "skill_only", (False, True): "no_skill_only",
                    (False, False): "neither"}[(arms["skill"], arms["no-skill"])]] += 1
        if "no-skill" in arms:
            for arm_name, passed in arms.items():
                if arm_name == "no-skill":
                    continue
                counts = paired_arms.setdefault((solver_id, arm_name, model, tier),
                                                {"both": 0, "arm_only": 0, "no_skill_only": 0, "neither": 0})
                counts[{(True, True): "both", (True, False): "arm_only", (False, True): "no_skill_only",
                        (False, False): "neither"}[(passed, arms["no-skill"])]] += 1
    out = {"cells": table, "paired": [{"solver": s, "model": m, "tier": t, **counts}
                                      for (s, m, t), counts in sorted(paired.items())]}
    if any(arm in cards.CARD_ARMS for (_, arm, _, _) in paired_arms):
        out["paired_arms"] = [{"solver": s, "arm": a, "model": m, "tier": t, **counts}
                              for (s, a, m, t), counts in sorted(paired_arms.items())]
    return out


def command_report(args):
    run_folder = Path(args.work_root).resolve() / args.run_id
    verdict_file = getattr(args, "verdict_file", None) or "verdict.json"
    report_name = "report.json" if verdict_file == "verdict.json" else verdict_file.replace("verdict_", "report_", 1)
    rows = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((run_folder / "trials").glob(f"*/{verdict_file}"))]
    summary = summarise(rows)
    write_json(run_folder / report_name, summary)
    print(f"\n{len(rows)} trials ({verdict_file}) in {run_folder}")
    print(f"{'solver':<16}{'arm':<13}{'model':<20}{'tier':<6}{'accepted':>9}{'rate':>7}  {'95% CI':<15}{'flagged':>8}{'skill used':>11}{'outside':>8}")
    for cell in summary["cells"]:
        print(f"{cell['solver']:<16}{cell['arm']:<13}{cell['model']:<20}{cell['tier']:<6}"
              f"{cell['accepted']:>4}/{cell['trials']:<4}{cell['rate']:>7.2f}  "
              f"[{cell['ci95'][0]:.2f}, {cell['ci95'][1]:.2f}]  {cell['flagged']:>7}{cell['skill_used']:>11}{cell['outside']:>8}")
        others = {status: count for status, count in cell["statuses"].items() if status != "accepted"}
        if others:
            print(f"{'':<16}{'':<13}not accepted: " + ", ".join(f"{count} {status}" for status, count in sorted(others.items())))
        n = cell["trials"]
        shown_txt = f", shown {cell['shown_accepted']}/{cell['shown_total']}" if cell["shown_total"] else ""
        gap_txt = (f", subopt {cell['suboptimal_count']} (mean gap {cell['mean_suboptimal_rel_gap']:.3f})"
                   if cell["suboptimal_count"] else "")
        print(f"{'':<16}{'':<13}per session: {cell['modelling_attempts'] / n:.1f} attempts ({cell['turns'] / n:.1f} turns), "
              f"att1-ok {cell['attempt_1_runnable']}/{n}{shown_txt}{gap_txt}, {cell['session_seconds'] / n:.0f} s, "
              f"{cell['tokens']['output_tokens'] / n:,.0f} out / {cell['tokens']['cache_read_input_tokens'] / n:,.0f} cache-read tok")
    for pair in summary["paired"]:
        print(f"paired {pair['solver']} {pair['model']} {pair['tier']}: both {pair['both']}, skill only "
              f"{pair['skill_only']}, no-skill only {pair['no_skill_only']}, neither {pair['neither']}")
    for pair in summary.get("paired_arms", []):
        print(f"paired {pair['solver']} {pair['arm']} vs no-skill ({pair['model']} {pair['tier']}): "
              f"both {pair['both']}, {pair['arm']} only {pair['arm_only']}, no-skill only {pair['no_skill_only']}, "
              f"neither {pair['neither']}")
    return 0


def command_selftest(args):
    """Without any agent: every reference solution must be accepted, and the statements an
    agent gets must hold no concrete value in an example, nor an example the validator
    accepts. Also counts the printed examples the validators accept as published."""
    benchmark = BENCHMARKS[args.benchmark]
    if hasattr(benchmark, "selftest"):
        rows = benchmark.selftest(args.data, judge.run_in_image)
        failures = 0
        for task_id, example, empty, truncated in rows:
            ok = example == "valid" and empty != "valid" and truncated != "valid"
            failures += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {task_id}: README example {example}, empty answer {empty}, "
                  f"truncated answer {truncated}", flush=True)
        return 1 if failures else 0
    tasks = benchmark.tasks(args.data, csv(args.tiers))
    image = benchmark.VALIDATOR_IMAGE  # the reference solutions need what the validators need

    def check(task):
        files = benchmark.reference_submission(task)
        outcome = judge.run_submission(image, files, args.run_timeout)
        solution = judge.extract_solution(outcome.stdout)
        reference = benchmark.validate(task, solution, judge.run_in_image)[0] if solution else "no_solution"
        original = [benchmark.validate(task, example, judge.run_in_image)[0]
                    for example in benchmark.printed_examples(task)]
        redacted, left = [], []
        for block in benchmark.redacted_examples(task):
            left += benchmark.concrete_values(block)
            try:
                json.loads(block)
            except ValueError:
                continue
            redacted.append(benchmark.validate(task, block, judge.run_in_image)[0])
        return task, reference, original, redacted, left

    failures = 0
    counts = {tier: {"tasks": 0, "reference accepted": 0, "with a printed example": 0,
                     "printed example accepted": 0, "redacted example accepted": 0,
                     "values left after redaction": 0} for tier in csv(args.tiers)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for task, reference, original, redacted, left in pool.map(check, tasks):
            count = counts[task.tier]
            count["tasks"] += 1
            count["reference accepted"] += reference == "valid"
            count["with a printed example"] += bool(original)
            count["printed example accepted"] += "valid" in original
            count["redacted example accepted"] += "valid" in redacted
            count["values left after redaction"] += len(left)
            if reference != "valid" or "valid" in redacted or left:
                failures += 1
                print(f"FAIL {task.id}: reference {reference}, redacted examples {redacted}, values left {left[:5]}",
                      flush=True)
            elif "valid" in original:
                print(f"leak {task.id}: the printed example passes the validator", flush=True)
    for tier, count in counts.items():
        print(tier, json.dumps(count))
    return 1 if failures else 0


def _claim_attempt_dir(attempts_dir, max_attempts):
    """Atomically claim the next `attempt_XX` folder (1..max_attempts), or return `(None, None)` if capped."""
    attempts_dir.mkdir(parents=True, exist_ok=True)
    for num in range(1, max_attempts + 1):
        candidate = attempts_dir / f"attempt_{num:02d}"
        try:
            candidate.mkdir(exist_ok=False)
            return num, candidate
        except FileExistsError:
            continue
    return None, None


def _snapshot_submission(attempt_dir, files):
    """Write normalized submission files into `attempt_dir` before running."""
    for rel_path, data in files.items():
        target = attempt_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def command_exec(args):
    """What `./run-submission` calls in a workspace: enforce attempt cap, snapshot `submission/`,
    run in the solver container, log attempt metadata, and print what it printed."""
    # A program may print characters the console encoding lacks (IDP-Z3 prints ⨯ and ∈); printing
    # them must not crash run-submission and hide the output from the agent.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    folder = Path(args.submission)
    if not (folder / "run.sh").is_file():
        print("submission/run.sh does not exist")
        return 2
    try:
        files = judge.submission_files(folder)
    except ValueError as error:
        print(str(error))
        return 2

    attempts_env = os.environ.get(ATTEMPTS_DIR_ENV)
    attempts_dir = Path(attempts_env) if attempts_env else None
    max_attempts = int(os.environ.get(MAX_ATTEMPTS_ENV, str(DEFAULT_MAX_ATTEMPTS)))
    attempt_num, attempt_dir = (None, None)
    if attempts_dir is not None:
        attempt_num, attempt_dir = _claim_attempt_dir(attempts_dir, max_attempts)
        if attempt_dir is None:
            print(f"Attempt budget exhausted: you have already used all {max_attempts} ./run-submission calls. "
                  "Do not call ./run-submission again; finalize your best model in submission/ and finish.")
            return 1
        _snapshot_submission(attempt_dir, files)

    run_files, run_args = dict(files), ()
    if getattr(args, "instance", None):  # the instance the agent may test with, passed as the judge passes each
        name = Path(args.instance).name
        run_files[name] = Path(args.instance).read_bytes()
        run_args = (name,)
    outcome = judge.run_submission(args.solver, run_files, args.run_timeout, args.memory_mb, args=run_args)
    solution = (None if (outcome.error or outcome.timed_out or args.output == "text")
                else judge.extract_solution(outcome.stdout))
    has_solution = (False if (outcome.error or outcome.timed_out)
                    else (bool(outcome.stdout.strip()) if args.output == "text" else solution is not None))

    if attempts_dir is not None and attempt_dir is not None:
        log_entry = {
            "attempt": attempt_num,
            "dir": attempt_dir.name,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "files": sorted(files),
            "exit_code": outcome.code,
            "seconds": round(outcome.seconds, 2),
            "timed_out": outcome.timed_out,
            "error": outcome.error,
            "has_json_solution": has_solution,
        }
        with open(attempts_dir / "attempts.jsonl", "a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(log_entry, sort_keys=True) + "\n")

    if outcome.error:
        print(f"{EXEC_COULD_NOT_START}{outcome.error}")
        return 3
    if outcome.timed_out:
        print(f"Stopped: run.sh exceeded {args.run_timeout} seconds. The judge stops it at the same limit.")
        return 1
    print(f"exit code {outcome.code}, {outcome.seconds:.1f} s")
    print("--- stdout ---")
    print(outcome.stdout[-20000:])
    print("--- stderr ---")
    print(outcome.stderr[-8000:])
    if args.output == "text":
        return 0  # the judge reads standard output as it is
    print("--- the judge would read ---")
    print(solution if solution is not None else "nothing: no JSON object on standard output")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m external_eval", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    def located(sub):
        sub.add_argument("--work-root", required=True, help="where runs are kept; outside any repository")
        sub.add_argument("--run-id", required=True)

    run = commands.add_parser("run", help="run the trials of a sweep that have no verdict yet, then report")
    run.add_argument("--benchmark", default=aspbench.NAME, choices=sorted(BENCHMARKS))
    run.add_argument("--data", required=True, help="the extracted benchmark archive")
    run.add_argument("--work-root", default=None)
    run.add_argument("--run-id", default=None)
    run.add_argument("--harness", default="claude", help="claude, or reference to hand in the benchmark's own solutions")
    run.add_argument("--models", default="haiku", help="comma-separated model names, as the harness takes them")
    run.add_argument("--solvers", default="clingo_asp", help=f"comma-separated integrations ({', '.join(sorted(judge.SOLVERS))})")
    run.add_argument("--arms", default="no-skill,skill")
    run.add_argument("--tiers", default="hard")
    run.add_argument("--limit", type=int, default=0, help="tasks per tier, drawn in a fixed order; 0 for all")
    run.add_argument("--sample-seed", type=int, default=0)
    run.add_argument("--task-order", default="name", choices=("name", "hash"),
                     help="name (alphabetical) or hash (deterministic shuffle so partial prefixes are unbiased)")
    run.add_argument("--tasks", help="comma-separated task ids, instead of --limit")
    run.add_argument("--seeds", type=int, default=1, help="sessions per task, solver, arm and model")
    run.add_argument("--examples", default="redacted", choices=("redacted", "original"))
    run.add_argument("--agent-timeout", type=int, default=1200, help="seconds per session")
    run.add_argument("--run-timeout", type=int, default=60, help="seconds per run of a submission")
    run.add_argument("--memory-mb", type=int, default=2048)
    run.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS,
                     help="hard cap on ./run-submission calls per session")
    run.add_argument("--jobs", type=int, default=1)
    run.add_argument("--harness-arg", action="append", default=[], help="an extra argument for the harness command")
    run.add_argument("--allow-inherited-instructions", action="store_true")
    run.add_argument("--allow-probing", action="store_true",
                     help="omit the prompt sentence disallowing exploratory probe scripts in submission/run.sh")
    run.add_argument("--skip-judge", action="store_true",
                     help="write pending_judge verdicts without running the judge (for deferred remote judging)")
    run.add_argument("--dry-run", action="store_true", help="print the trials, the command and the prompt")
    run.set_defaults(function=command_run)

    again = commands.add_parser("judge", help="judge the trials of a run again")
    located(again)
    again.add_argument("--data")
    again.add_argument("--not-accepted", action="store_true",
                       help="judge again only the trials whose verdict is not accepted")
    again.add_argument("--status", help="judge again only the trials with one of these statuses (comma-separated), "
                                        "such as pending_judge or validator_error")
    again.add_argument("--attempt", help="judge a snapshotted attempt (e.g. 1 or attempt_01) instead of workspace/submission")
    again.add_argument("--jobs", type=int, default=1, help="parallel judging workers")
    again.set_defaults(function=command_judge)

    report = commands.add_parser("report", help="print the pass rates of a run")
    located(report)
    report.add_argument("--verdict-file", default="verdict.json",
                        help="verdict filename per trial (e.g. verdict.json or verdict_attempt_01.json)")
    report.set_defaults(function=command_report)

    selftest = commands.add_parser("selftest", help="check the benchmark and the judge without an agent")
    selftest.add_argument("--benchmark", default=aspbench.NAME, choices=sorted(BENCHMARKS))
    selftest.add_argument("--data", required=True)
    selftest.add_argument("--tiers", default="easy,hard")
    selftest.add_argument("--run-timeout", type=int, default=120)
    selftest.add_argument("--jobs", type=int, default=4)
    selftest.set_defaults(function=command_selftest)

    execute = commands.add_parser("exec", help="run a submission folder in a solver image")
    execute.add_argument("--solver", required=True)
    execute.add_argument("--submission", required=True)
    execute.add_argument("--run-timeout", type=int, default=60)
    execute.add_argument("--memory-mb", type=int, default=2048)
    execute.add_argument("--instance", help="an instance file to pass to run.sh")
    execute.add_argument("--output", default="json", choices=("json", "text"),
                         help="what the judge reads: one JSON object, or standard output as it is")
    execute.set_defaults(function=command_exec)

    args = parser.parse_args(argv)
    if args.command == "run" and not args.dry_run and not (args.work_root and args.run_id):
        parser.error("run needs --work-root and --run-id (or --dry-run)")
    return args.function(args)


if __name__ == "__main__":
    sys.exit(main())
