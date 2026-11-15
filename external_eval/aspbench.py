"""ASP-Bench (Szeider, 2026; doi:10.5281/zenodo.18062939): tasks, statements, validation.

The archive is not in this repository. Its author encrypts it against training
contamination, so extract it into a folder git ignores (README.md says how) and pass that
folder as `root`. No file of the archive runs on the host: validators and reference
solutions run in the clingo image, which has the Python and the clingo package they need.

A statement is `problems/<tier>/<name>_<tier>.md`, with the instance inside the text and a
JSON example under "Output Format". Its validator, `..._ground_truth.py`, reads a JSON
solution on stdin and prints `{"valid": true|false, "message": ...}`.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import re

NAME = "aspbench"
TIERS = ("easy", "hard")
VALIDATOR_IMAGE = "clingo_asp"
VALIDATOR_TIMEOUT = 120

OUTPUT_HEADING = re.compile(r"^#+\s*output format\s*$", re.I | re.M)
JSON_BLOCK = re.compile(r"(```json\s*\n)(.*?)(```)", re.S)
NOTE = ("*The example is shortened: a value outside a list is replaced by its type, and a list "
        "shows its first entry only.*")
PLACEHOLDERS = {bool: "<boolean>", int: "<number>", float: "<number>", str: "<string>"}


@dataclass(frozen=True)
class Task:
    id: str          # "hard/37_car_sequencing"
    tier: str
    statement_path: Path
    validator_path: Path
    solution_path: Path


def tasks(root, tiers=TIERS):
    """Every task of the given tiers, in file order. Raises when the archive is incomplete."""
    root, found = Path(root), []
    for tier in tiers:
        if tier not in TIERS:
            raise ValueError(f"Unknown tier {tier!r}; use one of {', '.join(TIERS)}")
        for statement in sorted((root / "problems" / tier).glob(f"*_{tier}.md")):
            name = statement.stem[: -len(tier) - 1]
            task = Task(f"{tier}/{name}", tier, statement,
                        statement.with_name(f"{name}_{tier}_ground_truth.py"),
                        root / "solutions" / tier / f"{name}_{tier}_solution.py")
            if not task.validator_path.is_file():
                raise FileNotFoundError(f"No validator for {task.id}: {task.validator_path}")
            found.append(task)
    if not found:
        raise FileNotFoundError(f"No ASP-Bench statements under {root / 'problems'}")
    return found


# ---- Statements -------------------------------------------------------------------------

def shorten(value, in_list=False):
    """An output example with its answer removed and its shape kept.

    Outside a list every scalar becomes its type, so a printed optimum or a single-valued
    answer is gone while the keys stay. A list keeps its first entry as written, as a sample
    of a record's format, followed by "...".
    """
    if isinstance(value, list):
        return [shorten(value[0], True), "..."] if value else []
    if isinstance(value, dict):
        return {key: shorten(item, in_list) for key, item in value.items()}
    if in_list or value is None:
        return value
    return PLACEHOLDERS[type(value)]


def redact_examples(text):
    """`text` with each JSON example under "Output Format" shortened, and how many were.

    An example that does not parse is a placeholder already and stays as it is. In v1.1,
    37 of the 128 statements print an example their own validator accepts.
    """
    heading = OUTPUT_HEADING.search(text)
    if not heading:
        return text, 0
    count = 0

    def replace(match):
        nonlocal count
        try:
            example = json.loads(match.group(2))
        except ValueError:
            return match.group(0)
        count += 1
        return f"{match.group(1)}{json.dumps(shorten(example), indent=2)}\n{match.group(3)}\n\n{NOTE}"

    return text[: heading.end()] + JSON_BLOCK.sub(replace, text[heading.end():]), count


def statement(task, examples="redacted"):
    """The text an agent is given: `examples` is "redacted" (the default) or "original"."""
    text = task.statement_path.read_text(encoding="utf-8")
    if examples == "original":
        return text
    if examples != "redacted":
        raise ValueError(f"examples={examples!r}; use 'redacted' or 'original'")
    return redact_examples(text)[0]


def printed_examples(task):
    """The JSON examples a statement prints under "Output Format", as texts that parse."""
    text = task.statement_path.read_text(encoding="utf-8")
    heading = OUTPUT_HEADING.search(text)
    found = []
    for match in JSON_BLOCK.finditer(text[heading.end():] if heading else ""):
        try:
            json.loads(match.group(2))
        except ValueError:
            continue
        found.append(match.group(2))
    return found


# ---- Validation -------------------------------------------------------------------------

def validate(task, solution, run):
    """Give `solution` (JSON text) to the task's validator: ("valid" | "invalid" |
    "validator_error", message).

    `run(image, files, script, timeout)` runs `script` in an integration's image on `files`
    (see judge.run_in_image), which keeps the archive's code off the host.
    """
    outcome = run(VALIDATOR_IMAGE,
                  {"validator.py": task.validator_path.read_bytes(), "solution.json": solution.encode("utf-8")},
                  "cd /tmp && python3 /input/validator.py < /input/solution.json", VALIDATOR_TIMEOUT)
    if outcome.timed_out:
        return "validator_error", f"The validator exceeded {VALIDATOR_TIMEOUT} seconds"
    lines = [line for line in outcome.stdout.splitlines() if line.strip()]
    try:
        try:
            verdict = json.loads(outcome.stdout)   # some validators print it over several lines
        except ValueError:
            verdict = json.loads(lines[-1])
        valid = verdict["valid"]
    except (IndexError, ValueError, KeyError, TypeError):
        return "validator_error", (outcome.stderr or outcome.stdout)[-2000:].strip() or "The validator printed nothing"
    message = str(verdict.get("message", ""))[:2000]
    return ("valid" if valid is True else "invalid"), message


def reference_submission(task):
    """The archive's own solution as a submission, to check the pipeline end to end."""
    return {"run.sh": b"python3 solution.py\n", "solution.py": task.solution_path.read_bytes()}
