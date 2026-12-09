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
# Mechanically verified defective/redaction-broken v1.1 tasks excluded by default:
# - easy/47_dna_sequence_assembly: validator rejects valid optimal overlap 42 (expects 39)
# - hard/26_tower_of_hanoi: validator rejects valid optimal 16 moves (expects 19)
# - hard/49_auction_mechanism, hard/55_recipe_planning, easy/52_nim_game: validator requires
#   exact literal strings ("license_electronics", "roast_chicken", "losing") present only in
#   the Output Format example masked by redact_examples.
EXCLUDED = {
    "easy/47_dna_sequence_assembly",
    "easy/52_nim_game",
    "hard/26_tower_of_hanoi",
    "hard/49_auction_mechanism",
    "hard/55_recipe_planning",
}

OUTPUT_HEADING = re.compile(r"^#+\s*output format\s*$", re.I | re.M)
JSON_BLOCK = re.compile(r"(```json\s*\n)(.*?)(```)", re.S)
NOTE = "*In this example every value is replaced by its type, so it shows the shape of the answer only.*"
PLACEHOLDERS = {bool: "<boolean>", int: "<number>", float: "<number>", str: "<string>"}
# The parts of a JSON-like example: strings, <placeholders>, numbers, literals, and the two
# characters that decide what a string is (":" after a key, "|" between choices).
TOKEN = re.compile(r'"(?:[^"\\\n]|\\.)*"|<[^<>\n]*>|(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w.])'
                   r'|\b(?:true|false|null)\b|[:|]')


@dataclass(frozen=True)
class Task:
    id: str          # "hard/37_car_sequencing"
    tier: str
    statement_path: Path
    validator_path: Path
    solution_path: Path


def tasks(root, tiers=TIERS, *, include_excluded=False):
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
            if not include_excluded and task.id in EXCLUDED:
                continue
            found.append(task)
    if not found:
        raise FileNotFoundError(f"No ASP-Bench statements under {root / 'problems'}")
    return found


# ---- Statements -------------------------------------------------------------------------

def _kind(value):
    """What an entry of a list is: its placeholder, "list", "null", or a dict's keys."""
    if isinstance(value, dict):
        return tuple(sorted(value))
    return "list" if isinstance(value, list) else "null" if value is None else PLACEHOLDERS[type(value)]


def shorten(value):
    """An output example with every value replaced by its type, and each list cut to the
    first entry of each kind followed by "...". A list of scalars of different kinds is a
    tuple, such as [u, v, weight], and keeps every entry. Keys and nesting stay, so the
    shape of the answer does."""
    if isinstance(value, list):
        kinds = [_kind(item) for item in value]
        if len(set(kinds)) > 1 and not any(isinstance(item, (list, dict)) for item in value):
            return [shorten(item) for item in value]
        first = {}
        for kind, item in zip(kinds, value):
            first.setdefault(kind, shorten(item))
        return [*first.values(), "..."] if value else []
    if isinstance(value, dict):
        return {key: shorten(item) for key, item in value.items()}
    return value if value is None else PLACEHOLDERS[type(value)]


def render(value):
    """A shortened example as text, laid out as JSON, with <number>, <boolean> and the "..."
    of a cut list written bare, as in the examples that do not parse, so none reads as a
    string."""
    text = json.dumps(value, indent=2)
    return re.sub(r'"(<number>|<boolean>|\.\.\.)"(?!\s*:)', r"\1", text) + "\n"


def _values(text):
    """The tokens of a JSON-like text that are concrete values, as matches: not a key, not a
    <placeholder>, not null, and not one of the choices in `"a" | "b"`."""
    tokens = list(TOKEN.finditer(text))
    found = []
    for i, match in enumerate(tokens):
        token = match.group(0)
        before = tokens[i - 1].group(0) if i else ""
        after = tokens[i + 1].group(0) if i + 1 < len(tokens) else ""
        if token in (":", "|", "null", '"..."') or token.startswith("<") or "|" in (before, after):
            continue
        if re.fullmatch(r'"<[^<>]*>"', token):
            continue  # a placeholder written as a string
        if token.startswith('"') and after == ":" and not text[match.end():tokens[i + 1].start()].strip():
            continue  # a key
        found.append(match)
    return found


def mask_values(text):
    """A JSON-like text with each concrete value replaced by its type, for an example that
    does not parse (it holds "...", <placeholders> or choices)."""
    for match in reversed(_values(text)):
        token = match.group(0)
        kind = '"<string>"' if token.startswith('"') else "<boolean>" if token in ("true", "false") else "<number>"
        text = text[: match.start()] + kind + text[match.end():]
    return text


def concrete_values(text):
    """The concrete values left in a JSON-like text; a redacted example has none."""
    return [match.group(0) for match in _values(text)]


def redact_examples(text):
    """`text` with every value in the examples under "Output Format" replaced by its type,
    and how many examples changed.

    In v1.1, 37 of the 128 statements print an example their own validator accepts, and
    examples that do not parse as JSON print optima and parts of answers too.
    """
    heading = OUTPUT_HEADING.search(text)
    if not heading:
        return text, 0
    count = 0

    def replace(match):
        nonlocal count
        try:
            example = render(shorten(json.loads(match.group(2))))
        except ValueError:
            example = mask_values(match.group(2))
        if example == match.group(2):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{example}{match.group(3)}\n\n{NOTE}"

    return text[: heading.end()] + JSON_BLOCK.sub(replace, text[heading.end():]), count


def redacted_examples(task):
    """The example blocks of the statement as an agent gets it (see `statement`)."""
    text = statement(task)
    heading = OUTPUT_HEADING.search(text)
    return [match.group(2) for match in JSON_BLOCK.finditer(text[heading.end():] if heading else "")]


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
