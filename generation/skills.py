"""Validate, propose and regression-check versioned skill bundles.

Run only coordinator-chosen trusted regression commands. Candidate instructions
are never authority to choose their own acceptance tests.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

import yaml

from evaluation.execution import integration_folder

ROOT = Path(__file__).resolve().parents[1]
# Where canonical skills live: public skills, the Rosetta skills, and solver skills.
SKILL_ROOTS = ("skills", "rosetta-skills", "solvers")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(path)


def without_code(text):
    """Markdown without its code: a C++ lambda such as `[&](Node n)` looks like a link but is none."""
    text = re.sub(r"(?ms)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[`~]*[ \t]*$", "", text)
    # Only within a line, so that a stray backtick cannot hide the links after it.
    return re.sub(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)", "", text)


def now():
    return datetime.now(timezone.utc).isoformat()


def inside(path, parent):
    path, parent = Path(path).resolve(), Path(parent).resolve()
    if not path.is_relative_to(parent) or path == parent:
        raise ValueError(f"Path must be inside {parent}: {path}")
    return path


def hashes(folder):
    folder = Path(folder).resolve()
    result = {}
    for file in sorted(folder.rglob("*")):
        if file.is_symlink():
            raise ValueError(f"Skill bundles cannot contain symlinks: {file}")
        if file.is_file():
            result[file.relative_to(folder).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return result


# Text that ties a skill to this repository. A solver skill under solvers/<id>/skills/
# must work outside it, every file in the bundle included (evals/ too),
# so all of them are checked. This catches names only; whether a skill teaches a
# submission harness or the runner's behaviour is judged by the standalone review
# (skills/solver-setup/references/standalone-review.md). A repository path
# such as solvers/<id>/ counts only where it starts a path, not inside an upstream URL.
ROSETTA_TEXT = re.compile(
    r"(?i:DCP[-_ ]?Bench|Rosetta|dcp-eval|\bscratchpad\b)|generation[./]\w+|readiness_test|readiness\.json"
    r"|/input/|request\.json|\bbuild\(instance\)|(?<![\w./-])solvers/[a-z0-9_]+/|CONTRACT\.md"
    r"|\brun\.py\b|--instance-count|generated_models/|/home/[\w.-]+/|[A-Za-z]:[\\/]Users[\\/]")


def rosetta_mentions(folder):
    """Lines of a skill bundle that mention this repository, as `path:line: match`."""
    folder = Path(folder)
    hits = []
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if not path.is_file():
            continue
        lines = path.read_bytes().decode("utf-8", errors="replace").splitlines()
        hits += [f"{relative.as_posix()}:{number}: {match.group(0)}" for number, line in enumerate(lines, 1)
                 for match in [ROSETTA_TEXT.search(line)] if match]
    return hits

def integration_skill(root, solver_id):
    """The solver skill an integration's models are written from, and which of its
    interfaces they use, as (path relative to root, interface).

    An integration nested under its solver, `solvers/<solver>/<interface>/`, uses
    the one skill its solver's bindings share under `solvers/<solver>/skills/`, in
    the interface its folder is named after (see interface_entry). A flat
    integration, `solvers/<id>/`, has its own bundle under `solvers/<id>/skills/`
    and no interface. The path is None when there is no bundle, or several.
    """
    root = Path(root)
    folder = integration_folder(solver_id, root)
    nested = folder.parent != root / "solvers"
    found = sorted(((folder.parent if nested else folder) / "skills").glob("*/SKILL.md"))
    path = found[0].parent.relative_to(root).as_posix() if len(found) == 1 else None
    return path, folder.name if nested else None


def interface_entry(skill, interface):
    """The file an agent reads for one interface of a skill: `interfaces/<interface>.md`,
    or `interfaces/<interface>/README.md` when the interface needs more than one file.
    None when there is neither, or both."""
    folder = Path(skill) / "interfaces"
    found = [path for path in (folder / f"{interface}.md", folder / interface / "README.md") if path.is_file()]
    return found[0] if len(found) == 1 else None


# Every solver skill, solvers/<solver>/skills/<name>/, is named with this prefix: skills
# have no namespace, and once published a bare solver name (cpmpy, z3) would clash with
# that solver's own skills.
SOLVER_SKILL_PREFIX = "dcp-"

# A solver skill is a router SKILL.md and one card per interface, interfaces/<interface>.md,
# written with skills/solver-skill-card. These are that skill's hard limits: some harnesses
# truncate a longer file.
SOLVER_SKILL_FILES = {"SKILL.md", "interfaces", "evals"}
ROUTER_LINES = 60
CARD_LINES = 200
CARD_CHARACTERS = 5000
CARD_SECTIONS = ("## Minimal working example", "## API")


def is_solver_skill(folder):
    """Whether a bundle is a solver skill, solvers/<solver>/skills/<name>/."""
    folder = Path(folder).resolve()
    return folder.parent.name == "skills" and folder.parents[2].name == "solvers"


def check_solver_skill(folder, metadata):
    """A solver skill's shape: a short router, one card per interface, nothing else."""
    license_ = (metadata.get("metadata") or {}).get("solver-license")
    if not isinstance(license_, str) or not license_.strip():
        raise ValueError("A solver skill names the solver's own licence in metadata.solver-license "
                         "(an SPDX identifier, or commercial; per binding when they differ)")
    strays = sorted(path.name for path in folder.iterdir() if path.name not in SOLVER_SKILL_FILES)
    if "sources.md" in strays:
        raise ValueError("A solver skill's sources.md lives in solvers/<solver>/, outside the published "
                         "bundle; its documentation links go in the router's ## Documentation")
    if strays:
        raise ValueError(f"A solver skill holds only {', '.join(sorted(SOLVER_SKILL_FILES))}, "
                         f"not {strays}: examples belong in the card's minimal working example")
    lines = len((folder / "SKILL.md").read_text(encoding="utf-8").splitlines())
    if lines > ROUTER_LINES:
        raise ValueError(f"SKILL.md has {lines} lines; a solver skill's SKILL.md only routes "
                         f"to its interface cards (at most {ROUTER_LINES} lines)")
    interfaces = folder / "interfaces"
    cards = sorted(interfaces.glob("*.md")) if interfaces.is_dir() else []
    if not cards or any(not path.is_file() or path.suffix != ".md" for path in interfaces.iterdir()):
        raise ValueError("A solver skill has one card per interface, interfaces/<interface>.md, "
                         "and nothing else under interfaces/")
    for card in cards:
        shown = card.relative_to(folder).as_posix()
        text = card.read_text(encoding="utf-8")
        if len(text.splitlines()) > CARD_LINES or len(text) > CARD_CHARACTERS:
            raise ValueError(f"{shown} has {len(text.splitlines())} lines and {len(text)} characters; "
                             f"a card stays within {CARD_LINES} lines and {CARD_CHARACTERS} characters")
        missing = [section for section in CARD_SECTIONS if not re.search(rf"(?m)^{re.escape(section)}\b", text)]
        if not text.startswith("# ") or missing:
            raise ValueError(f"{shown} is not a card: it starts with a '# ' title and has the sections "
                             f"{', '.join(CARD_SECTIONS)}" + (f" (missing {', '.join(missing)})" if missing else ""))


def validate(folder, project=False):
    folder = Path(folder).resolve()
    text = (folder / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
    if not match:
        raise ValueError("Missing YAML frontmatter")
    metadata = yaml.safe_load(match[1])
    if not isinstance(metadata, dict):
        raise ValueError("Frontmatter must be a mapping")
    name, description = metadata.get("name"), metadata.get("description")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64 or name != folder.name:
        raise ValueError("Skill name must match its directory and use lowercase letters/digits/hyphens")
    if is_solver_skill(folder) and not name.startswith(SOLVER_SKILL_PREFIX):
        raise ValueError(f"A solver skill's name starts with {SOLVER_SKILL_PREFIX!r}: {SOLVER_SKILL_PREFIX}{name}")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        raise ValueError("Invalid description")
    allowed = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    if set(metadata) - allowed:
        raise ValueError("Unknown frontmatter fields")
    for field in ("license", "compatibility", "allowed-tools"):
        if field in metadata and (not isinstance(metadata[field], str) or not metadata[field].strip()):
            raise ValueError(f"Invalid {field}")
    if len(metadata.get("compatibility", "")) > 500:
        raise ValueError("Compatibility too long")
    extra = metadata.get("metadata", {})
    if not isinstance(extra, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in extra.items()):
        raise ValueError("Metadata must map strings to strings")
    files = hashes(folder)
    if is_solver_skill(folder):
        check_solver_skill(folder, metadata)
    for file in folder.rglob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", without_code(file.read_text(encoding="utf-8"))):
            # External URLs, anchors, and template placeholders such as (<URL>) are not files.
            if "://" in link or link.startswith("#") or "<" in link:
                continue
            target = inside(file.parent / link.split("#")[0], folder)
            if not target.is_file():
                raise ValueError(f"Broken resource link: {link} (links must point at an existing file; "
                                 "for a folder, link a file in it such as its README.md)")
    # The entrypoint routes to each interface, so an interface it does not link
    # is one no agent finds. An interface with a folder of its own enters through
    # its README.md, which in turn links every other file of the folder.
    def links(file):
        return {(file.parent / link.split("#")[0]).resolve()
                for link in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf-8"))
                if "://" not in link and not link.startswith("#") and "<" not in link}
    interfaces = folder / "interfaces"
    linked = links(folder / "SKILL.md")
    entries = sorted(interfaces.glob("*.md")) + sorted(interfaces.glob("*/README.md"))
    for entry in entries:
        shown = entry.relative_to(folder).as_posix()
        if entry.resolve() not in linked:
            raise ValueError(f"{shown} is not linked from SKILL.md (add it to the interface table)")
        if entry.name == "README.md":
            if (interfaces / f"{entry.parent.name}.md").is_file():
                raise ValueError(f"interfaces/{entry.parent.name} is both a file and a folder; keep one")
            inside_links = links(entry)
            for file in sorted(entry.parent.rglob("*")):
                if file.is_file() and file != entry and file.resolve() not in inside_links:
                    raise ValueError(f"{file.relative_to(folder).as_posix()} is not linked from {shown}")
    if interfaces.is_dir():
        strays = [path.name for path in sorted(interfaces.iterdir())
                  if not (path.is_file() and path.suffix == ".md") and not (path / "README.md").is_file()]
        if strays:
            raise ValueError("interfaces/ holds an <interface>.md file or an <interface>/ folder "
                             f"with a README.md, not {strays}")
    if project:
        # Provenance is a plain sources.md: which documentation the instructions
        # came from. Bundle bytes are hashed per attempt, where it matters.
        # A solver skill lists its documentation in the router; how its cards
        # were checked stays unpublished, in solvers/<solver>/sources.md.
        if is_solver_skill(folder):
            if not (Path(folder).resolve().parents[1] / "sources.md").is_file():
                raise ValueError("Solver skill needs solvers/<solver>/sources.md: tested versions "
                                 "and how the cards were checked")
        elif not (folder / "sources.md").is_file():
            raise ValueError("Project skill needs sources.md listing the documentation used")
        # Evals are optional, as in the Agent Skills standard: they are a tool
        # for improving a skill against its own test cases, not an artifact
        # every bundle owes. When present they are checked for the shape that
        # standard uses - id, prompt, expected_output and string assertions.
        manifest = folder / "evals/evals.json"
        if manifest.is_file():
            cases = read(manifest)
            if cases.get("skill_name") != name or not cases.get("evals"):
                raise ValueError("Eval manifest must name this skill and list cases")
            ids = set()
            for case in cases["evals"]:
                identifier = case.get("id") if isinstance(case, dict) else None
                if (identifier is None or identifier in ids
                        or not case.get("prompt") or not case.get("expected_output")):
                    raise ValueError("Each eval needs a unique id, a prompt and an expected_output")
                ids.add(identifier)
                assertions = case.get("assertions", [])
                if any(not isinstance(item, str) or not item.strip() for item in assertions):
                    raise ValueError("Eval assertions are plain strings, one statement each")
    return {"name": name, "files": files, "entrypoint_lines": len(text.splitlines()), "project_checked": project}


def propose(run, skill, candidate, evidence):
    run = inside(ROOT / "generation/runs" / run, ROOT / "generation/runs")
    if not (run / "run.json").is_file():
        raise ValueError("Initialize the run first")
    skill = inside(skill, ROOT)
    if not any(skill.is_relative_to(ROOT / part) for part in SKILL_ROOTS):
        raise ValueError("Canonical skill must live in skills/, rosetta-skills/ or solvers/")
    candidate = Path(candidate).resolve()
    original = validate(skill, project=True)
    if validate(candidate, project=True)["name"] != original["name"]:
        raise ValueError("Proposed skill name changed")
    evidence = str(evidence).strip()
    if not evidence:
        raise ValueError("Provide the observed failure and evidence path")
    proposal = run / "skill-changes" / uuid.uuid4().hex
    proposal.mkdir(parents=True)
    shutil.copytree(skill, proposal / "before" / skill.name)
    shutil.copytree(candidate, proposal / "candidate" / skill.name)
    write(proposal / "proposal.json", {"schema_version": 1, "target": str(skill.relative_to(ROOT)),
          "name": skill.name, "base_hashes": hashes(skill), "candidate_hashes": hashes(candidate),
          "evidence": evidence, "created_at": now(), "status": "proposed"})
    log_change(proposal, "skill_proposed", {"target": skill.relative_to(ROOT).as_posix(), "evidence": evidence})
    return str(proposal)


def proposal_data(path):
    path = inside(path, ROOT / "generation/runs")
    return path, read(path / "proposal.json")


def log_change(path, kind, data):
    from .manage import _append_event
    run = next((p for p in Path(path).parents if (p / "run.json").is_file()), None)
    if run is None:
        raise ValueError("Skill change has no run")
    _append_event(run, kind, {"proposal": Path(path).resolve().relative_to(ROOT).as_posix(), **data})


def check_proposal(path, checks_file):
    path, data = proposal_data(path)
    if data["status"] != "proposed":
        raise ValueError("Check each immutable proposal once; create a new proposal to retry")
    checks = read(checks_file)
    if not isinstance(checks, list) or not checks:
        raise ValueError("Checks must be a nonempty list of trusted argv/timeout objects")
    for check in checks:
        argv = check.get("argv")
        if not isinstance(argv, list) or not argv or any(not isinstance(x, str) for x in argv) or not any("{skill}" in x for x in argv):
            raise ValueError("Each check needs argv and a {skill} argument")
        if not 0 < check.get("timeout", 60) <= 600:
            raise ValueError("Check timeout must be 1..600 seconds")
    results = []
    for version, expected in (("before", data["base_hashes"]), ("candidate", data["candidate_hashes"])):
        bundle = path / version / data["name"]
        if hashes(bundle) != expected:
            raise ValueError("Proposal snapshot changed")
        validate(bundle, project=True)
        for check in checks:
            # The checks run from the repository root, so the recorded command names no machine path.
            argv = [arg.replace("{skill}", bundle.relative_to(ROOT).as_posix()) for arg in check["argv"]]
            try:
                result = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=check.get("timeout", 60))
                record = {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
            except subprocess.TimeoutExpired:
                record = {"returncode": None, "stderr": "timeout", "stdout": ""}
            results.append({"version": version, "argv": argv, **record})
        if hashes(bundle) != expected:
            raise ValueError("Regression command changed its skill snapshot")
    passed = all(r["returncode"] == 0 for r in results if r["version"] == "candidate")
    write(path / "checks.json", {"checks": checks, "results": results, "passed": passed, "at": now()})
    data["status"] = "validated" if passed else "rejected"
    data["checks_hash"] = hashlib.sha256((path / "checks.json").read_bytes()).hexdigest()
    write(path / "proposal.json", data)
    log_change(path, "skill_checked", {"status": data["status"]})
    return {"status": data["status"], "results": results}


def apply(path):
    path, data = proposal_data(path)
    target = inside(ROOT / data["target"], ROOT)
    if not any(target.is_relative_to(ROOT / part) for part in SKILL_ROOTS):
        raise ValueError("Canonical target is outside skill locations")
    candidate = path / "candidate" / data["name"]
    if data["status"] != "validated" or not read(path / "checks.json")["passed"]:
        raise ValueError("Only validated proposals can be applied")
    if hashlib.sha256((path / "checks.json").read_bytes()).hexdigest() != data["checks_hash"]:
        raise ValueError("Validation evidence changed")
    if hashes(target) != data["base_hashes"] or hashes(candidate) != data["candidate_hashes"]:
        raise ValueError("Canonical skill or candidate changed; rebase into a new proposal")
    validate(candidate, project=True)
    # Both resolved locations stay under this checkout; retain the original for rollback.
    stage = inside(target.parent / (".skill-stage-" + uuid.uuid4().hex), ROOT)
    backup = inside(path / "previous-live-bundle", ROOT)
    shutil.copytree(candidate, stage)
    target.rename(backup)
    try:
        stage.rename(target)
    except OSError:
        backup.rename(target)
        raise
    data.update(status="applied", applied_at=now())
    write(path / "proposal.json", data)
    log_change(path, "skill_applied", {"target": str(target)})
    return {"status": "applied", "target": str(target), "backup": str(backup)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sub = commands.add_parser("validate"); sub.add_argument("skill")
    sub.add_argument("--project", action="store_true", help="Also require sources.md and behavioural cases")
    sub = commands.add_parser("propose")
    for field in ("run", "skill", "candidate", "evidence"): sub.add_argument("--" + field, required=True)
    sub = commands.add_parser("check"); sub.add_argument("proposal"); sub.add_argument("--checks", required=True)
    sub = commands.add_parser("apply"); sub.add_argument("proposal")
    sub = commands.add_parser("rosetta-mentions", help="List lines of a skill that name this repository; exit 1 on any")
    sub.add_argument("skill")
    args = parser.parse_args()
    try:
        if args.command == "validate": result = validate(args.skill, args.project)
        elif args.command == "propose": result = propose(args.run, args.skill, args.candidate, args.evidence)
        elif args.command == "check": result = check_proposal(args.proposal, args.checks)
        elif args.command == "rosetta-mentions":
            hits = rosetta_mentions(args.skill)
            print("\n".join(hits) if hits else f"OK: {args.skill} names nothing of this repository")
            return 1 if hits else 0
        else: result = apply(args.proposal)
        print(json.dumps(result, indent=2))
        return 1 if isinstance(result, dict) and result.get("status") == "rejected" else 0
    except (ValueError, OSError, KeyError, yaml.YAMLError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
