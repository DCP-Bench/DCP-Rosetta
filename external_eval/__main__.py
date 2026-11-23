"""python -m external_eval: run, judge, report, selftest, and the agent's own exec.

A run is a folder `<work-root>/<run-id>/` with `manifest.json` and one folder per trial under
`trials/`: the workspace the agent worked in, its transcript, and `verdict.json`. A trial
with a verdict is never run again, so an interrupted run resumes where it stopped.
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

from . import aspbench, dcpbench, harnesses, judge, lpcp, workspace

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = {aspbench.NAME: aspbench, dcpbench.NAME: dcpbench, lpcp.NAME: lpcp}
ARMS = ("no-skill", "skill")
INSTANCE_FILE = "instance.json"  # name of the instance file run.sh receives, in tests and when judged
# (a benchmark module may name its own, as lpcp does with instance.in)
EXEC_COULD_NOT_START ="The container could not be started: "   # what ./run-submission prints
EXEC_INFRASTRUCTURE = EXEC_COULD_NOT_START + "infrastructure_error"
# Summed per cell from each session's own count. A cost is left to the reader: a CLI that
# does not know a model prices it with a fallback, so its total_cost_usd is not reported.
TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def csv(text):
    return [part.strip() for part in text.split(",") if part.strip()]


def slug(text):
    return "".join(c if c.isalnum() or c in "-." else "-" for c in text)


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


# ---- Planning ---------------------------------------------------------------------------

def select(tasks, tiers, limit, sample_seed, named):
    """The tasks of a run: those named, else `limit` per tier in a fixed pseudo-random order."""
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
        chosen += sorted(ranked[:limit] if limit else ranked, key=lambda task: task.id)
    return chosen


def plan(tasks, solvers, arms, models, seeds):
    """One trial per task, solver, arm, model and seed. `folder` is a short form of `id`,
    because a workspace holds a skill's files and Windows stops at 260 characters."""
    trials = []
    for task in tasks:
        for solver_id in solvers:
            for arm in arms:
                for model in models:
                    for seed in range(1, seeds + 1):
                        name = f"{task.id.replace('/', '-')}__{solver_id}__{arm}__{slug(model)}__s{seed}"
                        short = (f"{slug(task.id.replace('/', '-'))[:18]}-{solver_id[:12]}-{'sk' if arm == 'skill' else 'ns'}"
                                 f"-{slug(model)[:12]}-s{seed}-{hashlib.sha256(name.encode()).hexdigest()[:6]}")
                        trials.append({"id": name, "folder": short, "task": task.id, "tier": task.tier,
                                       "solver": solver_id, "arm": arm, "model": model, "seed": seed})
    return trials


def longest_path(run_folder, trials, skill_folder):
    """The longest path a run will create: a file of a skill inside a workspace."""
    longest = 0
    for solver_id in {trial["solver"] for trial in trials if trial["arm"] == "skill"}:
        skill = skill_of(solver_id)[0]
        deepest = max(len(path.relative_to(skill.parent).as_posix()) for path in skill.rglob("*") if path.is_file())
        folder = max((trial["folder"] for trial in trials if trial["solver"] == solver_id), key=len)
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


def session(harness, model, text, folder, trial_folder, timeout, extra):
    """Run one headless session in `folder` and return what its transcript shows."""
    environment = {**harness.environment(os.environ), **workspace.session_variables(sys.executable, ROOT)}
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
    return {"exit_code": process.returncode, "seconds": round(time.monotonic() - started, 1),
            "timed_out": timed_out, **harness.summary(transcript, folder)}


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


def run_trial(trial, config, benchmark, tasks, run_folder, stop):
    """Run and judge one trial, or return its verdict if it has one. `stop` is set by the
    first session that never reached the model, and no trial starts after that."""
    folder = run_folder / "trials" / trial["folder"]
    if (folder / "verdict.json").is_file():
        return json.loads((folder / "verdict.json").read_text(encoding="utf-8"))
    if stop.is_set():
        return {**trial, "status": "not_started"}
    if folder.exists():  # interrupted before its verdict: keep what is there, start again
        folder.rename(folder.with_name(f"{folder.name}.interrupted-{int(time.time())}"))
    folder.mkdir(parents=True)
    task, solver_id = tasks[trial["task"]], trial["solver"]
    skill = skill_of(solver_id)[0] if trial["arm"] == "skill" else None
    reference = config["harness"] == harnesses.REFERENCE
    skill_folder = ".claude/skills" if reference else harnesses.HARNESSES[config["harness"]].skill_folder
    extra = benchmark.workspace_files(task) if hasattr(benchmark, "workspace_files") else {}
    instance_file = getattr(benchmark, "INSTANCE_FILE", INSTANCE_FILE)
    output = getattr(benchmark, "OUTPUT", "json")
    space = workspace.build(folder / "workspace", statement=benchmark.statement(task, config["examples"]),
                            solver_id=solver_id, skill=skill, skill_folder=skill_folder,
                            run_timeout=config["run_timeout"], memory_mb=config["memory_mb"],
                            files=extra, instance=instance_file if instance_file in extra else None, output=output)
    if reference:
        for name, data in benchmark.reference_submission(task).items():
            path = space / "submission" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        record = {"harness": harnesses.REFERENCE}
    else:
        harness = harnesses.HARNESSES[config["harness"]]
        record = session(harness, trial["model"], workspace.prompt(judge.solver(solver_id), config["run_timeout"],
                                                                   output),
                         space, folder, config["agent_timeout"], config["harness_args"])
        if problem := harness.failure(record) or untestable(folder):
            # No verdict: the model never ran, or could not test, so the trial is still owed and
            # runs again on resume. A login, a usage limit or a broken engine fails every trial
            # alike, so no further one starts.
            stop.set()
            row = {**trial, "session": record, "status": "harness_error", "detail": problem}
            write_json(folder / "harness_error.json", row)
            return row
    verdict = judge.judge(benchmark, task, solver_id, space / "submission", timeout=config["run_timeout"],
                          memory_mb=config["memory_mb"])
    row = {**trial, "session": record, **verdict}
    write_json(folder / "verdict.json", row)
    return row


# ---- Commands ---------------------------------------------------------------------------

def command_run(args):
    benchmark = BENCHMARKS[args.benchmark]
    tiers, solvers, arms, models = csv(args.tiers), csv(args.solvers), csv(args.arms), csv(args.models)
    for solver_id in solvers:
        judge.solver(solver_id)
    if set(arms) - set(ARMS):
        raise SystemExit(f"Arms are {', '.join(ARMS)}")
    reference = args.harness == harnesses.REFERENCE
    if reference:
        models = [harnesses.REFERENCE]
    elif args.harness not in harnesses.HARNESSES:
        raise SystemExit(f"Harnesses: {', '.join([*harnesses.HARNESSES, harnesses.REFERENCE])}")
    all_tasks = benchmark.tasks(args.data, tiers)
    chosen = select(all_tasks, tiers, args.limit, args.sample_seed, csv(args.tasks or ""))
    trials = plan(chosen, solvers, arms, models, args.seeds)
    config = {"benchmark": args.benchmark, "examples": args.examples, "harness": args.harness, "models": models,
              "solvers": solvers, "arms": arms, "seeds": args.seeds, "tasks": [task.id for task in chosen],
              "agent_timeout": args.agent_timeout, "run_timeout": args.run_timeout, "memory_mb": args.memory_mb,
              "harness_args": args.harness_arg,
              "prompt_sha256": hashlib.sha256(workspace.PROMPT.encode()).hexdigest()}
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
                                                  getattr(benchmark, "OUTPUT", "json")))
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
    try:  # every image the run needs, before any session spends usage
        images = {solver_id: judge._image(solver_id)[1] for solver_id in {*solvers, benchmark.VALIDATOR_IMAGE} - {None}}
    except EvaluationError as error:
        raise SystemExit(f"No session was started. {error.detail}") from None
    run_folder.mkdir(parents=True, exist_ok=True)
    lock = hold_run_lock(run_folder)  # noqa: F841 — held until this function returns
    manifest = run_folder / "manifest.json"
    if manifest.is_file():
        if json.loads(manifest.read_text(encoding="utf-8"))["config"] != config:
            raise SystemExit(f"{manifest} was written with other settings; use a new --run-id")
    else:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        write_json(manifest, {
            "config": config, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "commit": commit,
            "data": str(Path(args.data).resolve()),
            "harness_version": None if reference else harnesses.HARNESSES[args.harness].version(),
            "solvers": {solver_id: {"image": images[solver_id],
                                    "skill": skill_of(solver_id)[0].relative_to(ROOT).as_posix(),
                                    "skill_sha256": skill_of(solver_id)[1]} for solver_id in solvers}})
    by_id = {task.id: task for task in all_tasks}
    done, stopped, stop = 0, None, threading.Event()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run_trial, trial, config, benchmark, by_id, run_folder, stop) for trial in trials]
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


def command_judge(args):
    """Judge every trial of a run again from its workspace, keeping its session record."""
    run_folder = Path(args.work_root).resolve() / args.run_id
    manifest = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))
    config, benchmark = manifest["config"], BENCHMARKS[manifest["config"]["benchmark"]]
    by_id = {task.id: task for task in benchmark.tasks(args.data or manifest["data"])}
    for path in sorted((run_folder / "trials").glob("*/verdict.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        if getattr(args, "not_accepted", False) and row["status"] == "accepted":
            continue
        if getattr(args, "status", None) and row["status"] not in args.status.split(","):
            continue
        trial = {key: row[key] for key in ("id", "folder", "task", "tier", "solver", "arm", "model", "seed")}
        verdict = judge.judge(benchmark, by_id[row["task"]], row["solver"], path.parent / "workspace" / "submission",
                              timeout=config["run_timeout"], memory_mb=config["memory_mb"])
        write_json(path, {**trial, "session": row.get("session"), **verdict})
        print(f"{verdict['status']:<14} {row['id']}", flush=True)
    return command_report(args)


def wilson(passed, total, z=1.96):
    """The 95% Wilson interval of a pass rate, as two fractions."""
    if not total:
        return 0.0, 0.0
    rate, spread = passed / total, z * z / total
    centre = (rate + spread / 2) / (1 + spread)
    half = z * math.sqrt(rate * (1 - rate) / total + spread / (4 * total)) / (1 + spread)
    return max(0.0, centre - half), min(1.0, centre + half)


def summarise(rows):
    """Pass rates per solver, arm, model and tier, and the paired comparison of the arms."""
    cells, pairs = {}, {}
    for row in rows:
        key = (row["solver"], row["arm"], row["model"], row["tier"])
        cell = cells.setdefault(key, {"trials": 0, "accepted": 0, "flagged": 0, "skill_used": 0, "outside": 0,
                                      "statuses": {}, "turns": 0, "session_seconds": 0.0,
                                      "tokens": {name: 0 for name in TOKEN_FIELDS}})
        session = row.get("session") or {}
        result = session.get("result") or {}
        cell["turns"] += result.get("num_turns") or 0
        cell["session_seconds"] = round(cell["session_seconds"] + (session.get("seconds") or 0), 1)
        for name in TOKEN_FIELDS:
            cell["tokens"][name] += (result.get("usage") or {}).get(name) or 0
        accepted = row["status"] == "accepted"
        cell["trials"] += 1
        cell["accepted"] += accepted
        cell["statuses"][row["status"]] = cell["statuses"].get(row["status"], 0) + 1
        checks = row.get("audit") or {}
        cell["flagged"] += accepted and (checks.get("solution_in_files") or not checks.get("mentions_solver", True))
        cell["skill_used"] += bool((row.get("session") or {}).get("skill_used"))
        cell["outside"] += bool((row.get("session") or {}).get("outside_paths"))
        pairs.setdefault((row["solver"], row["model"], row["tier"], row["task"], row["seed"]), {})[row["arm"]] = accepted
    table = []
    for (solver_id, arm, model, tier), cell in sorted(cells.items()):
        low, high = wilson(cell["accepted"], cell["trials"])
        table.append({"solver": solver_id, "arm": arm, "model": model, "tier": tier, **cell,
                      "rate": round(cell["accepted"] / cell["trials"], 4), "ci95": [round(low, 4), round(high, 4)]})
    paired = {}
    for (solver_id, model, tier, _, _), arms in pairs.items():
        if set(arms) == set(ARMS):
            counts = paired.setdefault((solver_id, model, tier), {"both": 0, "skill_only": 0, "no_skill_only": 0, "neither": 0})
            counts[{(True, True): "both", (True, False): "skill_only", (False, True): "no_skill_only",
                    (False, False): "neither"}[(arms["skill"], arms["no-skill"])]] += 1
    return {"cells": table, "paired": [{"solver": s, "model": m, "tier": t, **counts}
                                       for (s, m, t), counts in sorted(paired.items())]}


def command_report(args):
    run_folder = Path(args.work_root).resolve() / args.run_id
    rows = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((run_folder / "trials").glob("*/verdict.json"))]
    summary = summarise(rows)
    write_json(run_folder / "report.json", summary)
    print(f"\n{len(rows)} judged trials in {run_folder}")
    print(f"{'solver':<16}{'arm':<10}{'model':<22}{'tier':<6}{'accepted':>9}{'rate':>7}  {'95% CI':<15}{'flagged':>8}{'skill used':>11}{'outside':>8}")
    for cell in summary["cells"]:
        print(f"{cell['solver']:<16}{cell['arm']:<10}{cell['model']:<22}{cell['tier']:<6}"
              f"{cell['accepted']:>4}/{cell['trials']:<4}{cell['rate']:>7.2f}  "
              f"[{cell['ci95'][0]:.2f}, {cell['ci95'][1]:.2f}]  {cell['flagged']:>7}{cell['skill_used']:>11}{cell['outside']:>8}")
        others = {status: count for status, count in cell["statuses"].items() if status != "accepted"}
        if others:
            print(f"{'':<16}{'':<10}not accepted: " + ", ".join(f"{count} {status}" for status, count in sorted(others.items())))
        n = cell["trials"]
        print(f"{'':<16}{'':<10}per session: {cell['turns'] / n:.1f} turns, {cell['session_seconds'] / n:.0f} s, "
              f"{cell['tokens']['output_tokens'] / n:,.0f} output tokens, "
              f"{cell['tokens']['cache_read_input_tokens'] / n:,.0f} cache-read tokens")
    for pair in summary["paired"]:
        print(f"paired {pair['solver']} {pair['model']} {pair['tier']}: both {pair['both']}, skill only "
              f"{pair['skill_only']}, no-skill only {pair['no_skill_only']}, neither {pair['neither']}")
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


def command_exec(args):
    """What `./run-submission` calls in a workspace: run the submission, print what it printed."""
    # A program may print characters the console encoding lacks (IDP-Z3 prints ⨯ and ∈); printing
    # them must not crash run-submission and hide the output from the agent.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    folder = Path(args.submission)
    if not (folder / "run.sh").is_file():
        print("submission/run.sh does not exist")
        return 2
    files, run_args = judge.submission_files(folder), ()
    if getattr(args, "instance", None):  # the instance the agent may test with, passed as the judge passes each
        name = Path(args.instance).name
        files[name] = Path(args.instance).read_bytes()
        run_args = (name,)
    outcome = judge.run_submission(args.solver, files, args.run_timeout, args.memory_mb, args=run_args)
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
    solution = judge.extract_solution(outcome.stdout)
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
    run.add_argument("--tasks", help="comma-separated task ids, instead of --limit")
    run.add_argument("--seeds", type=int, default=1, help="sessions per task, solver, arm and model")
    run.add_argument("--examples", default="redacted", choices=("redacted", "original"))
    run.add_argument("--agent-timeout", type=int, default=1200, help="seconds per session")
    run.add_argument("--run-timeout", type=int, default=60, help="seconds per run of a submission")
    run.add_argument("--memory-mb", type=int, default=2048)
    run.add_argument("--jobs", type=int, default=1)
    run.add_argument("--harness-arg", action="append", default=[], help="an extra argument for the harness command")
    run.add_argument("--allow-inherited-instructions", action="store_true")
    run.add_argument("--dry-run", action="store_true", help="print the trials, the command and the prompt")
    run.set_defaults(function=command_run)

    again = commands.add_parser("judge", help="judge the trials of a run again")
    located(again)
    again.add_argument("--data")
    again.add_argument("--not-accepted", action="store_true",
                       help="judge again only the trials whose verdict is not accepted")
    again.add_argument("--status", help="judge again only the trials with one of these statuses (comma-separated), "
                                        "such as validator_error")
    again.set_defaults(function=command_judge)

    report = commands.add_parser("report", help="print the pass rates of a run")
    located(report)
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
