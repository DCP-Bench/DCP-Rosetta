"""The folder one agent session works in: the statement, an empty submission, a command to
test it, and the solver skill (or sliced card) in the arm that has one. Nothing else differs between arms."""
import os
from pathlib import Path
import shutil

PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")

# Files a coding agent reads from the folders above its working folder. A workspace under
# one of them would run with this repository's instructions, or another project's.
INSTRUCTION_FILES = (".git", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md")

# The script names no path of this checkout or trial folder: the runner gives a session the
# variables, so an agent that reads the script does not learn any host paths.
RUN_SUBMISSION = """#!/bin/sh
# Runs submission/ in the solver container, as the judge will, and prints what it printed.
cd "$(dirname "$0")" || exit 2
[ -n "$DCP_EXTERNAL_PYTHON" ] || {{ echo "run-submission works in a session the runner started"; exit 2; }}
PYTHONPATH="$DCP_EXTERNAL_REPO" exec "$DCP_EXTERNAL_PYTHON" -m external_eval exec --solver {solver_id} \\
    --submission submission --run-timeout {run_timeout} --memory-mb {memory_mb}{instance}{output}
"""


def session_variables(python, repo, *, attempts_dir=None, max_attempts=None):
    """What `run-submission` needs from the environment of the session that calls it."""
    variables = {"DCP_EXTERNAL_PYTHON": Path(python).as_posix(), "DCP_EXTERNAL_REPO": Path(repo).as_posix()}
    if attempts_dir is not None:
        variables["DCP_EXTERNAL_ATTEMPTS_DIR"] = Path(attempts_dir).as_posix()
    if max_attempts is not None:
        variables["DCP_EXTERNAL_MAX_ATTEMPTS"] = str(max_attempts)
    return variables


def inherited_instructions(folder):
    """The instruction files and repositories a workspace in `folder` would inherit."""
    folder = Path(folder).resolve()
    return [str(parent / name) for parent in (folder, *folder.parents) for name in INSTRUCTION_FILES
            if (parent / name).exists()]


JSON_OUTPUT = "reads the JSON object that `TASK.md` asks for from standard output"
TEXT_OUTPUT = "reads the answer that `TASK.md` asks for from standard output"
NO_PROBE_SENTENCE = (
    " Write an actual {solver_name} model in `submission/run.sh` before running `./run-submission`"
    " (do not use `submission/run.sh` for exploratory probe scripts)."
)


def prompt_template(*, allow_probing=False):
    """Return the base prompt template, optionally omitting the no-probing restriction."""
    if not allow_probing:
        return PROMPT
    assert NO_PROBE_SENTENCE in PROMPT
    return PROMPT.replace(NO_PROBE_SENTENCE, "")


def prompt(solver, run_timeout=None, output="json", *, allow_probing=False):
    """The prompt; a benchmark whose judge reads standard output as text (`output="text"`)
    gets the same words with "the answer" for "the JSON object". `run_timeout` is accepted
    for backwards compatibility and intentionally omitted from the prompt text."""
    text = prompt_template(allow_probing=allow_probing).format(
        solver_name=solver["name"], environment=solver["environment"]
    )
    assert JSON_OUTPUT in text
    return text if output == "json" else text.replace(JSON_OUTPUT, TEXT_OUTPUT)


def build(folder, *, statement, solver_id, skill, skill_folder, run_timeout, memory_mb, files=None, instance=None,
          output="json", skill_files=None):
    """Create the workspace at `folder`. `skill` is the skill bundle directory to install under
    `skill_folder`, or `skill_files` is a `{relative_path: str | bytes}` mapping to write under
    `skill_folder` (for card-ablation arms), or both None for `no-skill`.
    `files` are written next to TASK.md; `instance` names one of them that `./run-submission`
    passes to run.sh, as the judge passes each instance it checks."""
    folder = Path(folder)
    folder.mkdir(parents=True)
    (folder / "TASK.md").write_text(statement, encoding="utf-8", newline="\n")
    for name, data in (files or {}).items():
        (folder / name).write_bytes(data)
    (folder / "submission").mkdir()
    script = folder / "run-submission"
    script.write_text(RUN_SUBMISSION.format(solver_id=solver_id, run_timeout=run_timeout, memory_mb=memory_mb,
                                            instance=f" --instance {instance}" if instance else "",
                                            output="" if output == "json" else f" --output {output}"),
                      encoding="utf-8", newline="\n")
    if os.name != "nt":
        script.chmod(0o755)
    if skill is not None:
        skill = Path(skill)
        shutil.copytree(skill, folder / skill_folder / skill.name, ignore=shutil.ignore_patterns("__pycache__"))
    if skill_files:
        for rel_path, content in skill_files.items():
            target = folder / skill_folder / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8", newline="\n")
    return folder
