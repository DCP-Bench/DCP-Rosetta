"""external_eval: the benchmark adapter, the judge, workspaces and a whole run, against a
made-up archive and a faked container (no engine, no agent, no benchmark download)."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from external_eval import __main__ as cli
from external_eval import aspbench, harnesses, judge, workspace

# Two stand-ins for an agent CLI, run as `python -c`. The first reads the prompt, hands in
# a submission and reports what a session reports; the second fails as an expired login does.
AGENT = r'''
import json, pathlib, sys
assert "TASK.md" in sys.stdin.read()
pathlib.Path("submission/run.sh").write_text("python3 solution.py\n")
pathlib.Path("submission/solution.py").write_text('{"answer": 42}\n')
skills = sorted(path.parent.name for path in pathlib.Path(".").glob(".claude/skills/*/SKILL.md"))
print(json.dumps({"type": "system", "subtype": "init", "skills": skills, "mcp_servers": []}))
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 3,
                  "usage": {"input_tokens": 10, "output_tokens": 5}, "permission_denials": []}))
'''
EXPIRED = r'''
import json
print(json.dumps({"type": "system", "subtype": "init", "skills": []}))
print(json.dumps({"type": "result", "subtype": "success", "is_error": True, "terminal_reason": "api_error",
                  "result": "Failed to authenticate", "usage": {"input_tokens": 0, "output_tokens": 0}}))
'''


class Scripted(harnesses.Claude):
    def __init__(self, script):
        self.script = script

    def command(self, model, extra=()):
        return [sys.executable, "-c", self.script]

    def version(self):
        return "scripted"

STATEMENT = """# Problem Statement

Pick the answer.

## Instance Data

```json
{"numbers": [40, 41, 42]}
```

## Output Format

```json
{"answer": 42, "found": true, "steps": [{"at": 1, "pick": "x"}, {"at": 2, "pick": "y"}]}
```

A placeholder stays:

```json
{"answer": <integer>}
```

An example that does not parse loses its values, and keeps its choices:

```json
{"cost": 7, "side": "left" | "right", "rows": [{"id": 1, "tag": "a"}, ...]}
```
"""


def archive(root, tier="hard", names=("01_demo", "02_other")):
    """A two-task archive in ASP-Bench's layout. A solution 'prints' its own text."""
    for folder in (root / "problems" / tier, root / "solutions" / tier):
        folder.mkdir(parents=True)
    for name in names:
        (root / "problems" / tier / f"{name}_{tier}.md").write_text(STATEMENT, encoding="utf-8")
        (root / "problems" / tier / f"{name}_{tier}_ground_truth.py").write_text("# validator\n", encoding="utf-8")
        (root / "solutions" / tier / f"{name}_{tier}_solution.py").write_text('{"answer": 42}\n', encoding="utf-8")
    return root


class FakeContainer:
    """Stands in for judge.run_in_image. A validator accepts {"answer": 42}; a submission
    prints its solution.py, or what `stdout` says."""

    def __init__(self, stdout=None, **outcome):
        self.calls, self.stdout, self.outcome = [], stdout, outcome

    def __call__(self, solver_id, files, script, timeout, memory_mb=2048):
        self.calls.append((solver_id, sorted(files), script))
        if "validator.py" in files:
            valid = json.loads(files["solution.json"]).get("answer") == 42
            return judge.Outcome(0, json.dumps({"valid": valid, "message": "checked"}), "", 0.1)
        if self.outcome:
            return judge.Outcome(**{"code": None, "stdout": "", "stderr": "", "seconds": 0.1, **self.outcome})
        stdout = self.stdout if self.stdout is not None else files.get("solution.py", b"").decode()
        return judge.Outcome(0, stdout, "", 0.1)


class Statements(unittest.TestCase):
    def test_shorten_masks_every_value_and_keeps_one_entry_per_list(self):
        example = {"cost": 7, "ok": True, "name": "a", "none": None, "rows": [[1, 2], [3, 4]],
                   "steps": [{"at": 1, "tags": ["p", "q"]}, {"at": 2, "tags": []}], "empty": []}
        self.assertEqual(aspbench.shorten(example), {
            "cost": "<number>", "ok": "<boolean>", "name": "<string>", "none": None,
            "rows": [["<number>", "..."], "..."], "steps": [{"at": "<number>", "tags": ["<string>", "..."]}, "..."],
            "empty": []})
        self.assertEqual(aspbench.concrete_values(json.dumps(aspbench.shorten(example))), [])

    def test_a_tuple_keeps_every_entry_and_mixed_records_one_of_each(self):
        example = {"edges": [[["1", "3", 10], ["a", "c", 10]], [["1", "4", 20], ["a", "d", 20]]]}
        self.assertEqual(aspbench.shorten(example),
                         {"edges": [[["<string>", "<string>", "<number>"], "..."], "..."]})
        rows = [{"step": "a", "at": 1}, {"step": "b", "at": 2}, {"task": "c", "at": 3}]
        self.assertEqual(aspbench.shorten(rows), [{"step": "<string>", "at": "<number>"},
                                                  {"task": "<string>", "at": "<number>"}, "..."])

    def test_numbers_booleans_and_cuts_are_written_bare(self):
        text = aspbench.render({"cost": "<number>", "ok": "<boolean>", "name": "<string>",
                                "set": ["<number>", "..."]})
        self.assertEqual(json.loads(text.replace("<number>", "0").replace("<boolean>", "true")
                                    .replace("...", "0")), {"cost": 0, "ok": True, "name": "<string>", "set": [0, 0]})
        self.assertNotIn('"<number>"', text)
        self.assertNotIn('"<boolean>"', text)
        self.assertNotIn('"..."', text)
        self.assertEqual(aspbench.concrete_values(text), [])

    def test_values_in_an_example_that_does_not_parse_are_masked(self):
        text = '{"k": 3, "name": "Ann", "ok": true, "x": -1.5, "pick": "a" | "b", "n": <integer 0-9>, "z": null, ...}'
        self.assertEqual(aspbench.concrete_values(text), ["3", '"Ann"', "true", "-1.5"])
        masked = aspbench.mask_values(text)
        self.assertEqual(masked, '{"k": <number>, "name": "<string>", "ok": <boolean>, "x": <number>, '
                                 '"pick": "a" | "b", "n": <integer 0-9>, "z": null, ...}')
        self.assertEqual(aspbench.concrete_values(masked), [])
        self.assertEqual(aspbench.concrete_values('{"q0": "v1", "id": "x2"}'), ['"v1"', '"x2"'])

    def test_only_examples_under_output_format_are_redacted(self):
        text, count = aspbench.redact_examples(STATEMENT)
        self.assertEqual(count, 2)
        self.assertIn('{"numbers": [40, 41, 42]}', text)          # instance data is untouched
        self.assertIn('{"answer": <integer>}', text)               # a placeholder is untouched
        self.assertNotIn('"answer": 42', text)
        self.assertIn('"answer": <number>', text)
        self.assertIn('{"cost": <number>, "side": "left" | "right", "rows": [{"id": <number>, "tag": "<string>"}, ...]}',
                      text)
        self.assertEqual(text.count(aspbench.NOTE), 2)

    def test_tasks_statement_and_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            tasks = aspbench.tasks(archive(Path(temp)), ("hard",))
            self.assertEqual([task.id for task in tasks], ["hard/01_demo", "hard/02_other"])
            self.assertEqual(aspbench.statement(tasks[0], "original"), STATEMENT)
            self.assertNotIn('"answer": 42', aspbench.statement(tasks[0]))
            self.assertEqual(len(aspbench.printed_examples(tasks[0])), 1)
            with self.assertRaises(ValueError):
                aspbench.tasks(temp, ("medium",))

    def test_validate_reads_the_verdict_and_reports_a_broken_validator(self):
        with tempfile.TemporaryDirectory() as temp:
            task = aspbench.tasks(archive(Path(temp)), ("hard",))[0]
            self.assertEqual(aspbench.validate(task, '{"answer": 42}', FakeContainer()), ("valid", "checked"))
            self.assertEqual(aspbench.validate(task, '{"answer": 1}', FakeContainer())[0], "invalid")
            printed = json.dumps({"valid": True, "message": "ok"}, indent=2) + "\n"   # over several lines
            spread = lambda *a, **k: judge.Outcome(0, printed, "", 0.1)  # noqa: E731
            self.assertEqual(aspbench.validate(task, "{}", spread), ("valid", "ok"))
            crashed = lambda *a, **k: judge.Outcome(1, "", "Traceback", 0.1)  # noqa: E731
            self.assertEqual(aspbench.validate(task, "{}", crashed), ("validator_error", "Traceback"))


class Judging(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.task = aspbench.tasks(archive(root / "archive"), ("hard",))[0]
        self.folder = root / "submission"
        self.folder.mkdir()

    def judged(self, container):
        return judge.judge(aspbench, self.task, "clingo_asp", self.folder, timeout=5, run=container)

    def test_extract_solution_takes_the_last_json_object(self):
        self.assertEqual(judge.extract_solution('log\n{"a": 1}\n{"a": 2}\n'), '{"a": 2}')
        self.assertEqual(judge.extract_solution('{\n "a": 1\n}\n'), '{\n "a": 1\n}')
        self.assertIsNone(judge.extract_solution("[1, 2]\nno json"))

    def test_extract_solution_reads_an_indented_object_whole(self):
        # An indented object whose list puts one inner object per line: its last line that
        # parses is an inner element, not the answer.
        indented = '{\n  "order": [1, 2],\n  "details": [\n    {"id": 1},\n    {"id": 2}\n  ]\n}\n'
        self.assertEqual(json.loads(judge.extract_solution(indented)), {"order": [1, 2], "details": [{"id": 1}, {"id": 2}]})
        self.assertEqual(json.loads(judge.extract_solution("solving...\ndone\n" + indented))["order"], [1, 2])

    def test_statuses(self):
        self.assertEqual(self.judged(FakeContainer())["status"], "no_submission")
        (self.folder / "run.sh").write_bytes(b"python3 model.py\r\n")
        (self.folder / "model.py").write_text("import clingo\n", encoding="utf-8")
        container = FakeContainer(stdout='{"answer": 42}\n')
        accepted = self.judged(container)
        self.assertEqual(accepted["status"], "accepted")
        self.assertEqual(accepted["audit"], {"mentions_solver": True, "solution_in_files": False})
        self.assertIn("exec sh run.sh", container.calls[0][2])
        self.assertEqual(self.judged(FakeContainer(stdout='{"answer": 1}'))["status"], "rejected")
        self.assertEqual(self.judged(FakeContainer(stdout="nothing"))["status"], "no_solution")
        self.assertEqual(self.judged(FakeContainer(timed_out=True))["status"], "timeout")
        self.assertEqual(self.judged(FakeContainer(code=2, stderr="boom"))["status"], "run_error")
        self.assertEqual(self.judged(FakeContainer(error="image missing"))["status"], "infrastructure_error")

    def test_windows_line_endings_are_removed_and_a_written_out_answer_is_flagged(self):
        (self.folder / "run.sh").write_bytes(b"cat answer.json\r\n")
        (self.folder / "answer.json").write_text('{ "answer": 42 }', encoding="utf-8")
        self.assertEqual(judge.submission_files(self.folder)["run.sh"], b"cat answer.json\n")
        verdict = self.judged(FakeContainer(stdout='{"answer": 42}'))
        self.assertEqual(verdict["audit"], {"mentions_solver": False, "solution_in_files": True})

    def test_an_unknown_solver_is_refused(self):
        with self.assertRaises(ValueError):
            judge.solver("gurobipy_python")


class Workspaces(unittest.TestCase):
    def build(self, folder, skill):
        return workspace.build(folder, statement="the task", solver_id="clingo_asp", skill=skill,
                               skill_folder=".claude/skills", run_timeout=60, memory_mb=2048)

    def test_the_arms_differ_only_by_the_skill(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            skill = temp / "dcp-demo"
            (skill / "interfaces").mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: dcp-demo\n---\n", encoding="utf-8")
            (skill / "interfaces" / "asp.md").write_text("asp", encoding="utf-8")
            without, with_skill = self.build(temp / "a", None), self.build(temp / "b", skill)
            files = lambda root: sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())  # noqa: E731
            self.assertEqual(files(without), ["TASK.md", "run-submission"])
            self.assertEqual(files(with_skill), [".claude/skills/dcp-demo/SKILL.md",
                                                 ".claude/skills/dcp-demo/interfaces/asp.md", "TASK.md", "run-submission"])
            script = (without / "run-submission").read_bytes()
            self.assertEqual(script, (with_skill / "run-submission").read_bytes())
            self.assertNotIn(b"\r", script)
            self.assertIn(b"--solver clingo_asp", script)
            self.assertIn(b'"$DCP_EXTERNAL_PYTHON" -m external_eval exec', script)
            self.assertNotIn(str(cli.ROOT.name).encode(), script)      # the script names no path of the checkout
            self.assertEqual(workspace.session_variables("C:\\venv\\python.exe", "C:\\repo"),
                             {"DCP_EXTERNAL_PYTHON": "C:/venv/python.exe", "DCP_EXTERNAL_REPO": "C:/repo"})
            self.assertTrue((without / "submission").is_dir())

    def test_the_prompt_names_the_solver_and_asks_for_a_skill_only_if_there_is_one(self):
        text = workspace.prompt(judge.solver("picat"), 60)
        self.assertIn("with Picat", text)
        self.assertIn("If a skill for Picat is available, use it.", text)
        self.assertEqual(text.lower().count("skill"), 1)       # that sentence and nothing else
        self.assertIn("Do not set an internal time limit inside your solver call.", text)
        self.assertNotIn("60 seconds", text)
        self.assertIn("only execution channel", text)
        self.assertIn("exploratory probe scripts", text)
        self.assertNotIn("{", text)

    def test_instructions_above_a_workspace_are_found(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp).resolve()
            (temp / "AGENTS.md").write_text("x", encoding="utf-8")
            (temp / "runs" / "one").mkdir(parents=True)
            self.assertIn(str(temp / "AGENTS.md"), workspace.inherited_instructions(temp / "runs" / "one"))


class Harnesses(unittest.TestCase):
    def test_a_session_that_never_reached_the_model_is_a_failure_of_the_harness(self):
        failure = harnesses.Claude().failure
        spent = {"input_tokens": 10, "output_tokens": 5}
        self.assertIsNone(failure({"result": {"is_error": False, "usage": spent}}))
        self.assertIsNone(failure({"result": {"is_error": True, "subtype": "error_max_turns", "usage": spent}}))
        self.assertIsNone(failure({"result": None, "timed_out": True}))
        self.assertIn("exit code 1", failure({"result": None, "timed_out": False, "exit_code": 1}))
        self.assertEqual(failure({"result": {"terminal_reason": "api_error", "result": "OAuth session expired"}}),
                         "OAuth session expired")
        self.assertIn("before the model ran", failure({"result": {"is_error": True, "usage": {}}}))

    def test_claude_runs_headless_with_project_settings_only(self):
        command = harnesses.Claude().command("haiku", ["--max-budget-usd", "1"])
        for part in ("--print", "haiku", "stream-json", "acceptEdits", "Bash(./run-submission*)",
                     "Bash(sh ./run-submission*)", "--strict-mcp-config"):
            self.assertIn(part, command)
        self.assertEqual(command[command.index("--tools") + 1], "Bash,Read,Write,Edit,Glob,Grep,Skill")
        self.assertEqual(command[command.index("--setting-sources") + 1], "project")
        self.assertEqual(command[command.index("--permission-prompts") + 1], "none")
        self.assertEqual(command[-2:], ["--max-budget-usd", "1"])

    def test_a_host_session_does_not_leak_its_variables_into_a_child(self):
        own = {"PATH": "p", "ANTHROPIC_API_KEY": "k", "ANTHROPIC_BASE_URL": "u", "CLAUDE_CONFIG_DIR": "c"}
        self.assertEqual(harnesses.Claude().environment(own),
                         {**own, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"})      # a terminal: nothing is dropped
        nested = {**own, "CLAUDECODE": "1", "CLAUDE_CODE_SIMPLE": "1", "CLAUDE_EFFORT": "high",
                  "CLAUDE_CODE_OAUTH_TOKEN": "t"}
        self.assertEqual(harnesses.Claude().environment(nested),
                         {"PATH": "p", "ANTHROPIC_API_KEY": "k", "CLAUDE_CONFIG_DIR": "c", "CLAUDE_CODE_OAUTH_TOKEN": "t",
                          "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"})

    def test_summary_reads_what_loaded_the_cost_and_skill_use(self):
        events = [{"type": "system", "subtype": "init", "model": "m", "skills": ["dcp-clingo"], "mcp_servers": []},
                  {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill",
                                                                 "input": {"skill": "dcp-clingo"}}]}},
                  {"type": "result", "subtype": "success", "num_turns": 9, "total_cost_usd": 0.12}]
        summary = harnesses.Claude().summary("not json\n" + "\n".join(json.dumps(event) for event in events))
        self.assertEqual(summary["loaded"]["skills"], ["dcp-clingo"])
        self.assertEqual(summary["result"]["num_turns"], 9)
        self.assertTrue(summary["skill_used"])
        self.assertEqual(summary["skills_opened"], ["dcp-clingo"])
        self.assertFalse(harnesses.Claude().summary(json.dumps(events[0]))["skill_used"])
        built_in = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": "debug"}},
            {"type": "tool_use", "name": "Read", "input": {"file_path": "C:\\w\\.claude\\skills\\dcp-picat\\SKILL.md"}}]}}
        other = harnesses.Claude().summary(json.dumps(built_in))
        self.assertEqual(other["skills_opened"], ["dcp-picat", "debug"])
        self.assertTrue(other["skill_used"])
        self.assertFalse(harnesses.Claude().summary(json.dumps(
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill",
                                                           "input": {"skill": "debug"}}]}}))["skill_used"])

    def test_paths_outside_the_workspace_are_listed(self):
        space = "C:\\runs\\t\\workspace"
        calls = [("Read", {"file_path": "C:\\runs\\t\\workspace\\TASK.md"}),
                 ("Bash", {"command": 'cd "C:\\runs\\t\\workspace" && sh ./run-submission 2>/dev/null'}),
                 ("Bash", {"command": "ls /c/runs/t/workspace/submission; cat /c/Users/me/repo/solutions/a.py"}),
                 ("Read", {"file_path": "C:\\Users\\me\\repo\\AGENTS.md"}),
                 ("Write", {"file_path": "submission/run.sh", "content": "python3 /tmp/work/solve.py"})]
        events = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": values}]}}
                  for name, values in calls]
        summary = harnesses.Claude().summary("\n".join(json.dumps(event) for event in events), space)
        self.assertEqual(summary["outside_paths"], ["c:/users/me/repo/agents.md", "c:/users/me/repo/solutions/a.py"])
        self.assertEqual(harnesses.Claude().outside("/home/me/ws", "cat /home/me/ws/TASK.md /etc/passwd"), ["/etc/passwd"])
        spill = "C:\\Users\\me\\.claude\\projects\\C--runs-ws\\77b5-0bca\\tool-results\\b3q7.txt"
        self.assertEqual(harnesses.Claude().outside(space, spill), [])
        custom_spill = "/cw/dcp-eval/claude-config/projects/ws/abc/tool-results/x.txt"
        self.assertEqual(harnesses.Claude().outside("/cw/dcp-eval/runs/r1/trials/t1/workspace", custom_spill), [])


class Runs(unittest.TestCase):
    def test_selection_is_fixed_and_the_plan_is_the_full_product(self):
        with tempfile.TemporaryDirectory() as temp:
            tasks = aspbench.tasks(archive(Path(temp), names=[f"{n:02d}_t" for n in range(1, 9)]), ("hard",))
            first = cli.select(tasks, ["hard"], 3, 0, [])
            self.assertEqual(first, cli.select(tasks, ["hard"], 3, 0, []))
            self.assertEqual(len(first), 3)
            self.assertEqual(cli.select(tasks, ["hard"], 0, 0, []), tasks)
            hashed = cli.select(tasks, ["hard"], 0, 0, [], order="hash")
            self.assertEqual(len(hashed), len(tasks))
            self.assertEqual({t.id for t in hashed[:3]}, {t.id for t in first})
            self.assertEqual([t.id for t in cli.select(tasks, ["hard"], 0, 0, ["hard/02_t"])], ["hard/02_t"])
            trials = cli.plan(first, ["clingo_asp", "picat"], cli.ARMS, ["haiku"], 2)
            self.assertEqual(len(trials), 3 * 2 * len(cli.ARMS) * 1 * 2)
            self.assertEqual(len({trial["id"] for trial in trials}), len(trials))
            self.assertEqual(len({trial["folder"] for trial in trials}), len(trials))

    def test_summary_gives_rates_intervals_and_the_paired_comparison(self):
        def row(task, arm, status, **extra):
            return {"task": task, "tier": "hard", "solver": "picat", "arm": arm, "model": "m", "seed": 1,
                    "status": status, **extra}
        rows = [row("a", "skill", "accepted", session={"skill_used": True},
                    audit={"mentions_solver": True, "solution_in_files": False}),
                row("a", "no-skill", "rejected"),
                row("b", "skill", "accepted", audit={"mentions_solver": False, "solution_in_files": False}),
                row("b", "no-skill", "accepted", audit={"mentions_solver": True, "solution_in_files": True})]
        summary = cli.summarise(rows)
        no_skill, skill = summary["cells"]
        self.assertEqual((skill["accepted"], skill["trials"], skill["flagged"], skill["skill_used"]), (2, 2, 1, 1))
        self.assertEqual((no_skill["accepted"], no_skill["flagged"], no_skill["statuses"]["rejected"]), (1, 1, 1))
        self.assertEqual(summary["paired"], [{"solver": "picat", "model": "m", "tier": "hard", "both": 1,
                                              "skill_only": 1, "no_skill_only": 0, "neither": 0}])
        low, high = cli.wilson(8, 10)
        self.assertAlmostEqual(low, 0.490, places=3)
        self.assertAlmostEqual(high, 0.943, places=3)

    def test_agent_sessions_are_judged_and_a_failed_login_stops_the_run_without_verdicts(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            data = archive(temp / "archive")
            arguments = ["run", "--data", str(data), "--work-root", str(temp / "runs"), "--run-id", "t",
                         "--harness", "claude", "--models", "m", "--solvers", "clingo_asp", "--tiers", "hard",
                         "--allow-inherited-instructions"]
            run = temp / "runs" / "t"
            with patch.object(judge, "run_in_image", FakeContainer()), \
                    patch.object(judge, "_image", lambda solver_id: ({}, "sha256:test")), patch("builtins.print"):
                with patch.dict(harnesses.HARNESSES, {"claude": Scripted(EXPIRED)}):
                    self.assertEqual(cli.main(arguments), 2)
                self.assertEqual(list(run.glob("trials/*/verdict.json")), [])
                errors = list(run.glob("trials/*/harness_error.json"))
                self.assertEqual(len(errors), 1)                       # the run stopped at the first one
                self.assertEqual(json.loads(errors[0].read_text(encoding="utf-8"))["detail"], "Failed to authenticate")
                with patch.dict(harnesses.HARNESSES, {"claude": Scripted(AGENT)}):
                    self.assertEqual(cli.main(arguments), 0)           # the same command picks it up
            verdicts = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(run.glob("trials/*/verdict.json"))]
            self.assertEqual([(v["arm"], v["status"]) for v in verdicts],
                             [("no-skill", "accepted"), ("skill", "accepted")] * 2)
            self.assertEqual([v["session"]["loaded"]["skills"] for v in verdicts], [[], ["dcp-clingo"]] * 2)
            self.assertEqual(verdicts[0]["session"]["result"]["num_turns"], 3)
            self.assertTrue((run / "trials" / verdicts[0]["folder"] / "transcript.jsonl").is_file())

    def test_dcpbench_task_statement_and_judge(self):
        from external_eval import dcpbench
        tasks = {t.problem: t for t in dcpbench.tasks()}
        self.assertNotIn("knapsack", tasks)                        # named in the skills: left out
        task = tasks["appointment_scheduling"]
        text = dcpbench.statement(task)
        self.assertIn("`m`", text)
        self.assertIn("sh run.sh <instance file>", text)
        self.assertIn("instance.json", dcpbench.workspace_files(task))
        calls = []

        def container(stdout):
            def run(solver_id, files, script, timeout, memory_mb=2048):
                calls.append((sorted(files), script))
                return judge.Outcome(0, stdout, "", 0.1)
            return run

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "run.sh").write_text('python3 m.py "$1"\n', encoding="utf-8")
            verdict = judge.judge(dcpbench, task, "cpmpy_python", folder, timeout=5, run=container("no json"))
            self.assertEqual(verdict["status"], "no_solution")
            self.assertIn("instance.json", calls[0][0])
            self.assertTrue(calls[0][1].endswith("exec sh run.sh instance.json"))
            verdict = judge.judge(dcpbench, task, "cpmpy_python", folder, timeout=5, run=container('{"wrong": 1}'))
            self.assertEqual(verdict["status"], "rejected")
            self.assertIn("invalid_output", verdict["detail"])

    def test_dcpbench_problem_without_instances_runs_once_without_a_file(self):
        from external_eval import dcpbench
        every = {t.problem: t for t in dcpbench.tasks(tiers=dcpbench.TIERS)}
        self.assertEqual(every["knapsack"].tier, "skill_example")
        self.assertEqual(every["three_coins"].tier, "few")
        self.assertIn("is the instance the judge uses", dcpbench.statement(every["three_coins"]))
        task = every["abbots_puzzle"]
        self.assertEqual(task.tier, "embedded")
        self.assertIn("no instance file", dcpbench.statement(task))
        self.assertEqual(dcpbench.workspace_files(task), {})
        calls = []

        def container(solver_id, files, script, timeout, memory_mb=2048):
            calls.append((sorted(files), script))
            return judge.Outcome(0, '{"wrong": 1}', "", 0.1)

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "run.sh").write_text("python3 m.py\n", encoding="utf-8")
            verdict = judge.judge(dcpbench, task, "cpmpy_python", folder, timeout=5, run=container)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("instance.json", calls[0][0])
        self.assertTrue(calls[0][1].endswith("exec sh run.sh"))
        self.assertEqual(verdict["status"], "rejected")
        self.assertIn("invalid_output", verdict["detail"])

    def test_a_second_runner_on_the_same_run_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            first = cli.hold_run_lock(Path(temp))
            try:
                with self.assertRaises(SystemExit):
                    cli.hold_run_lock(Path(temp))
            finally:
                first.close()
            cli.hold_run_lock(Path(temp)).close()  # free again once the first runner is gone

    def test_an_agent_that_could_not_reach_the_engine_stops_the_run_without_a_verdict(self):
        broken = AGENT.replace('print(json.dumps({"type": "system"',
                               'print(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", '
                               '"tool_use_id": "t", "content": "The container could not be started: '
                               'infrastructure_error: Image unavailable"}]}}))\nprint(json.dumps({"type": "system"', 1)
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            data = archive(temp / "archive")
            arguments = ["run", "--data", str(data), "--work-root", str(temp / "runs"), "--run-id", "t",
                         "--harness", "claude", "--models", "m", "--solvers", "clingo_asp", "--tiers", "hard",
                         "--allow-inherited-instructions", "--jobs", "1"]
            run = temp / "runs" / "t"
            with patch.object(judge, "run_in_image", FakeContainer()), \
                    patch.object(judge, "_image", lambda solver_id: ({}, "sha256:test")), patch("builtins.print"), \
                    patch.dict(harnesses.HARNESSES, {"claude": Scripted(broken)}):
                self.assertEqual(cli.main(arguments), 2)
            self.assertEqual(list(run.glob("trials/*/verdict.json")), [])
            errors = list(run.glob("trials/*/harness_error.json"))
            self.assertEqual(len(errors), 1)
            self.assertIn("could not start a container", json.loads(errors[0].read_text(encoding="utf-8"))["detail"])

    def test_a_reference_run_goes_end_to_end_and_resumes_without_running_again(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            data = archive(temp / "archive")
            container = FakeContainer()
            arguments = ["run", "--data", str(data), "--work-root", str(temp / "runs"), "--run-id", "t",
                         "--harness", "reference", "--solvers", "clingo_asp", "--tiers", "hard"]
            with patch.object(judge, "run_in_image", container), \
                    patch.object(judge, "_image", lambda solver_id: ({}, "sha256:test")), \
                    patch("builtins.print"):
                self.assertEqual(cli.main(arguments), 0)
                calls = len(container.calls)
                self.assertEqual(cli.main(arguments), 0)
                self.assertEqual(len(container.calls), calls)        # every trial already had its verdict
                with self.assertRaises(SystemExit):                   # same run id, other settings
                    cli.main([*arguments, "--examples", "original"])
            run = temp / "runs" / "t"
            verdicts = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(run.glob("trials/*/verdict.json"))]
            self.assertEqual([(v["task"], v["arm"], v["status"]) for v in verdicts],
                             [("hard/01_demo", "no-skill", "accepted"), ("hard/01_demo", "skill", "accepted"),
                              ("hard/02_other", "no-skill", "accepted"), ("hard/02_other", "skill", "accepted")])
            self.assertEqual(verdicts[0]["id"], "hard-01_demo__clingo_asp__no-skill__reference__s1")
            self.assertTrue(verdicts[0]["folder"].startswith("hard-01-demo-clingo-asp-ns-reference-s1-"))
            without, with_skill = (run / "trials" / verdict["folder"] / "workspace" for verdict in verdicts[:2])
            self.assertTrue((with_skill / ".claude" / "skills" / "dcp-clingo" / "SKILL.md").is_file())
            self.assertFalse((without / ".claude").exists())
            self.assertNotIn('"answer": 42', (without / "TASK.md").read_text(encoding="utf-8"))
            manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["solvers"]["clingo_asp"]["skill"], "solvers/clingo/skills/dcp-clingo")
            self.assertEqual(json.loads((run / "report.json").read_text(encoding="utf-8"))["cells"][0]["rate"], 1.0)


class CardAblationsAndAuditFixes(unittest.TestCase):
    SIX_SOLVERS = ("cpmpy_python", "minizinc_gecode", "pumpkin_rust", "picat", "hermax", "paramita_python")
    TWELVE_SOLVERS = SIX_SOLVERS + ("gecode_cpp", "maxicp_java", "eclipse_clp", "idp_z3", "exact", "scip_python")

    def test_paramita_and_batch2_solvers_are_registered(self):
        info = judge.solver("paramita_python")
        self.assertEqual(info["name"], "Paramita")
        self.assertIn("Paramita 1.2.0", info["environment"])
        self.assertIn("EvalMaxSAT2022", info["environment"])
        self.assertEqual(info["marker"], r"paramita")
        for sid, expected_name in (
            ("gecode_cpp", "Gecode"), ("maxicp_java", "MaxiCP"), ("eclipse_clp", "ECLiPSe"),
            ("idp_z3", "IDP-Z3"), ("exact", "Exact"), ("scip_python", "SCIP"),
        ):
            self.assertEqual(judge.solver(sid)["name"], expected_name)
        self.assertIn("/opt/eclipse/lib/x86_64_linux", judge.solver("eclipse_clp")["setup"])
        # Exact marker must match actual solver imports/calls, not plain English prose.
        import re
        exact_pat = re.compile(judge.solver("exact")["marker"], re.IGNORECASE)
        self.assertTrue(exact_pat.search("from exact import Exact\ns = Exact()\n"))
        self.assertFalse(exact_pat.search("# compute the exact optimal answer in pure Python\n"))

    def test_all_twelve_pr35_cards_slice_deterministically_without_modelling_or_docs(self):
        from external_eval import cards
        for solver_id in self.TWELVE_SOLVERS:
            skill_name = cli.skill_of(solver_id)[0].name
            solver_name = judge.solver(solver_id)["name"]
            for arm in ("card-mwe", "card-api", "card-mwe-api"):
                rendered = cards.render_skill_md(solver_id, arm, skill_name=skill_name, solver_name=solver_name)
                self.assertTrue(rendered.startswith(f"---\nname: {skill_name}\ndescription:"))
                self.assertNotIn("## Modelling", rendered)
                self.assertNotIn("## Efficient modelling", rendered)
                self.assertNotIn("Docs:", rendered)
                if arm == "card-mwe":
                    self.assertIn("## Minimal working example (knapsack)", rendered)
                    self.assertNotIn("## API", rendered)
                elif arm == "card-api":
                    self.assertNotIn("## Minimal working example (knapsack)", rendered)
                    self.assertIn("## API", rendered)
                else:
                    self.assertIn("## Minimal working example (knapsack)", rendered)
                    self.assertIn("## API", rendered)
                    self.assertNotIn("## Efficient modelling", rendered)

    def test_all_twelve_cards_render_efficient_modelling_arm_without_docs(self):
        from external_eval import cards
        for solver_id in self.TWELVE_SOLVERS:
            skill_name = cli.skill_of(solver_id)[0].name
            solver_name = judge.solver(solver_id)["name"]
            rendered = cards.render_skill_md(solver_id, "card-mwe-api-mod", skill_name=skill_name, solver_name=solver_name)
            self.assertTrue(rendered.startswith(f"---\nname: {skill_name}\ndescription:"))
            self.assertIn("## Minimal working example (knapsack)", rendered)
            self.assertIn("## API", rendered)
            self.assertIn("## Efficient modelling", rendered)
            self.assertNotIn("Docs:", rendered)

    def test_allow_probing_omits_only_probe_restriction_sentence(self):
        import hashlib
        solver = {"name": "CPMpy", "environment": "Python 3.12 with CPMpy."}
        default_prompt = workspace.prompt(solver)
        unrestricted_prompt = workspace.prompt(solver, allow_probing=True)
        self.assertIn("exploratory probe scripts", default_prompt)
        self.assertNotIn("exploratory probe scripts", unrestricted_prompt)
        self.assertIn("`./run-submission` is the only execution channel.", unrestricted_prompt)
        self.assertNotIn("  .", unrestricted_prompt)
        default_sha = hashlib.sha256(workspace.prompt_template().encode()).hexdigest()
        unrestricted_sha = hashlib.sha256(workspace.prompt_template(allow_probing=True).encode()).hexdigest()
        self.assertNotEqual(default_sha, unrestricted_sha)

    def test_dcpbench_excludes_three_defective_problems_and_warns_dynamic_shapes(self):
        from external_eval import dcpbench
        multi = {t.problem for t in dcpbench.tasks(tiers=("multi",))}
        few_emb = {t.problem for t in dcpbench.tasks(tiers=("few", "embedded"))}
        excluded = {t.problem for t in dcpbench.tasks(tiers=("excluded",))}
        self.assertEqual(excluded, {"frog_circle", "handshaking", "coins_grid"})
        for bad in excluded:
            self.assertNotIn(bad, multi)
            self.assertNotIn(bad, few_emb)
        self.assertEqual(len(multi) + len(few_emb), 149)
        sample_multi = dcpbench.tasks(tiers=("multi",))[0]
        stmt = dcpbench.statement(sample_multi)
        self.assertIn("for `instance.json` only", stmt)
        self.assertIn("do not hardcode instance-dependent", stmt)

    def test_dcpbench_records_candidate_objective_vs_reference_optimum_when_suboptimal(self):
        from external_eval import dcpbench
        knapsack = [t for t in dcpbench.tasks(tiers=("skill_example",)) if t.problem == "knapsack"][0]
        inst = dcpbench.instances(knapsack)[0]
        # All zeros is feasible for 0/1 knapsack with objective 0, strictly suboptimal.
        zero_sol = json.dumps({"x": [0] * len(inst["values"])})
        verdict, detail, metrics = dcpbench.check_detail(knapsack, inst, zero_sol)
        self.assertEqual(verdict, "invalid")
        self.assertIn("suboptimal_solution", detail)
        self.assertEqual(metrics["objective_sense"], "maximize")
        self.assertEqual(metrics["candidate_objective"], 0)
        self.assertGreater(metrics["reference_optimum"], 0)
        self.assertIn("candidate=0", detail)

    def test_folder_names_stay_under_250_chars_and_preserve_interleaved_order(self):
        from external_eval import dcpbench
        tasks = dcpbench.tasks(tiers=("multi", "few", "embedded"))
        arms = ("no-skill", "card-mwe", "card-api", "card-mwe-api")
        trials = cli.plan(tasks, self.TWELVE_SOLVERS, arms, ["claude-haiku-5-5"], 1)
        self.assertEqual(len({t["folder"] for t in trials}), len(trials))
        # Interleaved order: first 4 trials share task[0] and solver[0] across the 4 arms.
        self.assertEqual([t["arm"] for t in trials[:4]], list(arms))
        self.assertEqual(len({t["task"] for t in trials[:48]}), 1)
        # No underscores mixed into folder names, no mid-word 'had-hermax' truncation.
        had = [t for t in trials if "hadamard" in t["task"] and t["solver"] == "hermax"][0]
        self.assertNotIn("_", had["folder"])
        self.assertIn("hadamard", had["folder"])
        longest = cli.longest_path(Path("C:/dcp-runs/card-multi-v1"), trials, ".claude/skills")
        self.assertLessEqual(longest, 250)

    def test_exec_enforces_attempt_cap_and_snapshots_each_attempt(self):
        import os
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            sub = temp / "submission"
            sub.mkdir()
            attempts_dir = temp / "attempts"
            env = {cli.ATTEMPTS_DIR_ENV: str(attempts_dir), cli.MAX_ATTEMPTS_ENV: "2"}
            container = FakeContainer(stdout='{"answer": 42}\n')
            with patch.dict(os.environ, env), patch.object(judge, "run_in_image", container), patch("builtins.print"):
                # Missing run.sh must not consume an attempt slot.
                self.assertEqual(cli.main(["exec", "--solver", "cpmpy_python", "--submission", str(sub)]), 2)
                self.assertFalse((attempts_dir / "attempt_01").exists())
                # Attempt 1
                (sub / "run.sh").write_text("python3 model.py\n", encoding="utf-8")
                (sub / "model.py").write_text("# v1\n", encoding="utf-8")
                self.assertEqual(cli.main(["exec", "--solver", "cpmpy_python", "--submission", str(sub)]), 0)
                # Attempt 2 (modified model)
                (sub / "model.py").write_text("# v2\n", encoding="utf-8")
                self.assertEqual(cli.main(["exec", "--solver", "cpmpy_python", "--submission", str(sub)]), 0)
                # Attempt 3 must be rejected by the cap without invoking container.
                self.assertEqual(cli.main(["exec", "--solver", "cpmpy_python", "--submission", str(sub)]), 1)
            self.assertEqual(len(container.calls), 2)
            self.assertEqual((attempts_dir / "attempt_01" / "model.py").read_text(encoding="utf-8"), "# v1\n")
            self.assertEqual((attempts_dir / "attempt_02" / "model.py").read_text(encoding="utf-8"), "# v2\n")
            self.assertFalse((attempts_dir / "attempt_03").exists())
            log = cli.read_attempts_log(attempts_dir)
            self.assertEqual(len(log), 2)
            self.assertTrue(all(e["has_json_solution"] and e["exit_code"] == 0 for e in log))

    def test_skip_judge_resume_card_staging_and_attempt_judging(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            data = archive(temp / "archive", names=("01_demo",))
            agent = r'''
import json, os, pathlib, sys
assert "TASK.md" in sys.stdin.read()
pathlib.Path("submission/run.sh").write_text("python3 solution.py\n")
pathlib.Path("submission/solution.py").write_text('{"answer": 1}\n')
att = pathlib.Path(os.environ["DCP_EXTERNAL_ATTEMPTS_DIR"]) / "attempt_01"
att.mkdir(parents=True)
(att / "run.sh").write_text("python3 solution.py\n")
(att / "solution.py").write_text('{"answer": 1}\n')
(att.parent / "attempts.jsonl").write_text(json.dumps({"attempt": 1, "exit_code": 0, "seconds": 0.1, "timed_out": False, "error": None, "has_json_solution": True}) + "\n")
pathlib.Path("submission/solution.py").write_text('{"answer": 42}\n')
skills = sorted(path.parent.name for path in pathlib.Path(".").glob(".claude/skills/*/SKILL.md"))
print(json.dumps({"type": "system", "subtype": "init", "skills": skills, "mcp_servers": []}))
if skills:
    print(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": skills[0]}}]}}))
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 4,
                  "usage": {"input_tokens": 10, "output_tokens": 5}, "permission_denials": []}))
'''
            run_args = ["run", "--data", str(data), "--work-root", str(temp / "runs"), "--run-id", "skip-t",
                        "--harness", "claude", "--models", "m", "--solvers", "cpmpy_python",
                        "--arms", "no-skill,card-mwe,card-api,card-mwe-api", "--tiers", "hard",
                        "--allow-inherited-instructions", "--skip-judge"]
            container = FakeContainer()
            with patch.object(judge, "run_in_image", container), \
                    patch.object(judge, "_image", lambda solver_id: ({}, "sha256:test")), \
                    patch.dict(harnesses.HARNESSES, {"claude": Scripted(agent)}), patch("builtins.print"):
                self.assertEqual(cli.main(run_args), 0)
                self.assertEqual(len(container.calls), 0)  # skipped judging!
                # Resume must skip all already-generated pending_judge trials.
                self.assertEqual(cli.main(run_args), 0)
                # Now judge final submissions targeting pending_judge.
                self.assertEqual(cli.main(["judge", "--work-root", str(temp / "runs"), "--run-id", "skip-t",
                                           "--data", str(data), "--status", "pending_judge", "--jobs", "2"]), 0)
                # And judge attempt_01 (which wrote {"answer": 1} -> rejected) without overwriting final verdict.json.
                self.assertEqual(cli.main(["judge", "--work-root", str(temp / "runs"), "--run-id", "skip-t",
                                           "--data", str(data), "--attempt", "1", "--jobs", "2"]), 0)
            run = temp / "runs" / "skip-t"
            manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["bench_commit"])
            self.assertEqual(set(manifest["solvers"]["cpmpy_python"]["arm_sha256"]),
                             {"card-mwe", "card-api", "card-mwe-api"})
            finals = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(run.glob("trials/*/verdict.json"))]
            att1s = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(run.glob("trials/*/verdict_attempt_01.json"))]
            self.assertTrue(all(v["status"] == "accepted" for v in finals))
            self.assertTrue(all(v["status"] == "rejected" for v in att1s))
            by_arm = {v["arm"]: v for v in finals}
            self.assertFalse(by_arm["no-skill"]["session"]["skill_used"])
            for arm in ("card-mwe", "card-api", "card-mwe-api"):
                self.assertTrue(by_arm[arm]["session"]["skill_used"])
                self.assertEqual(by_arm[arm]["session"]["modelling_attempts"], 1)
                self.assertTrue(by_arm[arm]["session"]["attempt_1_runnable"])
                sk = (run / "trials" / by_arm[arm]["folder"] / "workspace" / ".claude" / "skills" / "dcp-cpmpy" / "SKILL.md").read_text(encoding="utf-8")
                self.assertNotIn("## Modelling", sk)
                self.assertNotIn("## Efficient modelling", sk)
                self.assertNotIn("Docs:", sk)

    def test_himec_judge_two_phase_both_targets(self):
        from external_eval import dcpbench, himec_judge
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            run_dir = temp / "runs" / "himec-test"
            task = [t for t in dcpbench.tasks(tiers=("skill_example",)) if t.problem == "knapsack"][0]
            # Solve reference for every judged instance to get accepted solutions for final, and suboptimal all-zeros for attempt_01.
            from bench.dcp_bench.reference import load_reference, SOLVER_OPTIONS
            opt_by_json = {}
            sub_by_json = {}
            for inst in dcpbench.instances(task):
                key = json.dumps(inst)
                m, outs = load_reference(dcpbench._source(task), inst)
                assert m.solve(solver="ortools", **SOLVER_OPTIONS)
                opt_by_json[key] = json.dumps({"x": [int(v) for v in outs["x"].value()]})
                sub_by_json[key] = json.dumps({"x": [0] * len(inst["values"])})

            trial_dir = run_dir / "trials" / "dcp-knapsack-cpmpy-python-ns-m-s1-abcdef"
            (trial_dir / "workspace" / "submission").mkdir(parents=True)
            (trial_dir / "workspace" / "submission" / "run.sh").write_text("python3 opt.py\n", encoding="utf-8")
            (trial_dir / "workspace" / "submission" / "opt.py").write_text("import cpmpy\n", encoding="utf-8")
            (trial_dir / "attempts" / "attempt_01").mkdir(parents=True)
            (trial_dir / "attempts" / "attempt_01" / "run.sh").write_text("python3 sub.py\n", encoding="utf-8")
            (trial_dir / "attempts" / "attempt_01" / "sub.py").write_text("import cpmpy\n", encoding="utf-8")
            cli.write_json(run_dir / "manifest.json", {
                "config": {"benchmark": "dcpbench", "run_timeout": 10, "memory_mb": 2048},
                "data": "bench/dataset",
            })
            cli.write_json(trial_dir / "verdict.json", {
                "id": "dcp-knapsack__cpmpy_python__no-skill__m__s1",
                "folder": trial_dir.name, "task": task.id, "tier": task.tier,
                "solver": "cpmpy_python", "arm": "no-skill", "model": "m", "seed": 1,
                "status": "pending_judge",
                "session": {"modelling_attempts": 2, "attempt_1_runnable": True, "skill_used": False,
                            "result": {"usage": {"output_tokens": 100, "cache_read_input_tokens": 500}}},
            })

            def fake_run(solver_id, files, script, timeout, memory_mb=2048):
                key = files["instance.json"].decode("utf-8")
                return judge.Outcome(0, opt_by_json[key] if "opt.py" in files else sub_by_json[key], "", 0.25)

            with patch("builtins.print"):
                summary = himec_judge.judge_run(run_dir, target="both", jobs=1,
                                                runner=himec_judge.EngineRunner(fake_run))
            v_final = json.loads((trial_dir / "verdict.json").read_text(encoding="utf-8"))
            v_att1 = json.loads((trial_dir / "verdict_attempt_01.json").read_text(encoding="utf-8"))
            self.assertEqual(v_final["status"], "accepted")
            self.assertEqual(v_att1["status"], "rejected")
            self.assertEqual(v_att1["instances"][0]["candidate_objective"], 0)
            self.assertGreater(v_att1["instances"][0]["reference_optimum"], 0)
            self.assertEqual(summary["cells"][0]["final_accepted"], 1)
            self.assertEqual(summary["cells"][0]["attempt1_accepted"], 0)
            self.assertTrue((run_dir / "experiment1_summary.json").is_file())

    def test_hermax_contract_hides_pysat_and_detects_dummy_import(self):
        import re
        info = judge.solver("hermax")
        self.assertNotIn("pysat", info["environment"].lower())
        pat = re.compile(info["marker"], re.IGNORECASE)
        self.assertTrue(pat.search("from hermax.model import Model\nm = Model()\n"))
        self.assertFalse(pat.search("import hermax  # noqa\nfrom pysat.solvers import Solver\n"))

    def test_aspbench_excludes_five_defective_tasks_by_default(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "archive"
            archive(root, tier="easy", names=("01_ok", "47_dna_sequence_assembly", "52_nim_game"))
            archive(root, tier="hard", names=("02_ok", "26_tower_of_hanoi", "49_auction_mechanism", "55_recipe_planning"))
            default_ids = [t.id for t in aspbench.tasks(root)]
            self.assertEqual(default_ids, ["easy/01_ok", "hard/02_ok"])
            all_ids = [t.id for t in aspbench.tasks(root, include_excluded=True)]
            self.assertEqual(len(all_ids), 7)

    def test_himec_judge_aspbench_both_targets(self):
        from external_eval import himec_judge
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            data = archive(temp / "archive", names=("01_demo",))
            task = aspbench.tasks(data, ("hard",))[0]
            run_dir = temp / "runs" / "asp-himec-test"
            trial_dir = run_dir / "trials" / "hard-01-demo-cpmpy-python-mweapi-m-s1-abcdef"
            (trial_dir / "workspace" / "submission").mkdir(parents=True)
            (trial_dir / "workspace" / "submission" / "run.sh").write_text("python3 ok.py\n", encoding="utf-8")
            (trial_dir / "workspace" / "submission" / "ok.py").write_text("import cpmpy\n", encoding="utf-8")
            (trial_dir / "attempts" / "attempt_01").mkdir(parents=True)
            (trial_dir / "attempts" / "attempt_01" / "run.sh").write_text("python3 bad.py\n", encoding="utf-8")
            (trial_dir / "attempts" / "attempt_01" / "bad.py").write_text("import cpmpy\n", encoding="utf-8")
            cli.write_json(run_dir / "manifest.json", {
                "config": {"benchmark": "aspbench", "run_timeout": 10, "memory_mb": 2048},
                "data": str(data),
            })
            cli.write_json(trial_dir / "verdict.json", {
                "id": "hard-01_demo__cpmpy_python__card-mwe-api__m__s1",
                "folder": trial_dir.name, "task": task.id, "tier": task.tier,
                "solver": "cpmpy_python", "arm": "card-mwe-api", "model": "m", "seed": 1,
                "status": "pending_judge",
                "session": {"modelling_attempts": 2, "attempt_1_runnable": True, "skill_used": True,
                            "result": {"usage": {"output_tokens": 50, "cache_read_input_tokens": 200}}},
            })

            def fake_run(solver_id, files, script, timeout, memory_mb=2048):
                if solver_id == aspbench.VALIDATOR_IMAGE:
                    ans = json.loads(files["solution.json"].decode("utf-8"))["answer"]
                    # Simulate Apptainer startup warning + multi-line pretty-printed validator JSON.
                    body = "WARNING: Overriding HOME\n" + json.dumps({"valid": ans == 42, "message": "ok" if ans == 42 else "wrong"}, indent=2) + "\n"
                    return judge.Outcome(0, body, "", 0.05)
                return judge.Outcome(0, '{"answer": 42}\n' if "ok.py" in files else '{"answer": 1}\n', "", 0.15)

            with patch("builtins.print"):
                summary = himec_judge.judge_run(run_dir, data=str(data), target="both", jobs=2,
                                                runner=himec_judge.EngineRunner(fake_run))
            v_final = json.loads((trial_dir / "verdict.json").read_text(encoding="utf-8"))
            v_att1 = json.loads((trial_dir / "verdict_attempt_01.json").read_text(encoding="utf-8"))
            self.assertEqual(v_final["status"], "accepted")
            self.assertEqual(v_att1["status"], "rejected")
            self.assertEqual(summary["cells"][0]["final_accepted"], 1)
            self.assertEqual(summary["cells"][0]["attempt1_accepted"], 0)
            self.assertTrue((run_dir / "experiment1_summary.json").is_file())


if __name__ == "__main__":
    unittest.main()
