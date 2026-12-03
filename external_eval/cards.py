"""PR #35 solver skill cards and deterministic section slicing for card-ablation arms.

Each card under `skills/solver-skill-card/references/cards/<solver_id>.md` has a title
(`# <Title>`) followed by `## Minimal working example (knapsack)`, `## API`, `## Efficient modelling`,
and a trailing `Docs:` line. Card-ablation arms include only the title and the requested
section(s) — omitting `## Efficient modelling` and `Docs:` — wrapped in minimal YAML frontmatter so
Claude Code loads the card identically to a full solver skill.
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARDS_DIR = ROOT / "skills" / "solver-skill-card" / "references" / "cards"

MWE_HEADING = "## Minimal working example (knapsack)"
API_HEADING = "## API"
MODELLING_HEADING = "## Efficient modelling"

CARD_ARMS = {
    "card-mwe": (MWE_HEADING,),
    "card-api": (API_HEADING,),
    "card-mwe-api": (MWE_HEADING, API_HEADING),
    "card-mwe-api-mod": (MWE_HEADING, API_HEADING, MODELLING_HEADING),
}


def card_path(solver_id, cards_dir=CARDS_DIR):
    """Path to the PR #35 card for `solver_id`, raising FileNotFoundError if absent."""
    path = Path(cards_dir) / f"{solver_id}.md"
    if not path.is_file():
        raise FileNotFoundError(f"No solver card for {solver_id} at {path}")
    return path


def parse_card(text):
    """Split a PR #35 solver card into (title_line, {exact_h2_heading: section_text}).

    Code fences are tracked so `## ` lines inside code blocks are never treated as headings.
    Any trailing `Docs:` line outside code fences is stripped from its section.
    """
    lines = text.replace("\r\n", "\n").splitlines()
    title = None
    sections = {}
    current_heading = None
    current_lines = []
    in_fence = False

    def flush():
        if current_heading is not None:
            while current_lines and not current_lines[-1].strip():
                current_lines.pop()
            sections[current_heading] = "\n".join(current_lines)

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            if current_heading is not None:
                current_lines.append(line)
            continue
        if not in_fence:
            if stripped.startswith("Docs:"):
                continue
            if title is None and stripped.startswith("# ") and not stripped.startswith("## "):
                title = stripped
                continue
            if stripped.startswith("## "):
                flush()
                current_heading = stripped
                current_lines = [stripped]
                continue
        if current_heading is not None:
            current_lines.append(line)

    flush()
    if title is None:
        raise ValueError("Solver card is missing a top-level `# <Title>` heading")
    return title, sections


def slice_card(text, arm):
    """Return ONLY `# <Title>` plus the exact section(s) required by `arm` (never Docs)."""
    if arm not in CARD_ARMS:
        raise ValueError(f"Unknown card arm {arm!r}; expected one of {', '.join(CARD_ARMS)}")
    title, sections = parse_card(text)
    wanted = CARD_ARMS[arm]
    missing = [heading for heading in wanted if heading not in sections]
    if missing:
        raise ValueError(f"Solver card is missing required heading(s) for {arm}: {', '.join(missing)}")
    body = "\n\n".join([title, *(sections[heading] for heading in wanted)]) + "\n"
    if "\nDocs:" in body or body.startswith("Docs:") or (MODELLING_HEADING not in wanted and ("## Efficient modelling" in body or "## Modelling" in body)):
        raise ValueError(f"Sliced card for {arm} unexpectedly retained Modelling or Docs content")
    return body


def render_skill_md(solver_id, arm, *, skill_name, solver_name, cards_dir=CARDS_DIR):
    """Render the staged `SKILL.md` text for a card-ablation arm with minimal YAML frontmatter."""
    raw = card_path(solver_id, cards_dir).read_text(encoding="utf-8")
    body = slice_card(raw, arm)
    frontmatter = (
        "---\n"
        f"name: {skill_name}\n"
        f"description: Reference card for writing and running {solver_name} models. "
        f"Use when solving problems with {solver_name}.\n"
        "---\n\n"
    )
    return frontmatter + body


def card_digests(solver_id, arms, *, skill_name, solver_name, cards_dir=CARDS_DIR):
    """Return (card_path, raw_sha256, {arm: staged_skill_md_sha256}) for the requested card arms."""
    path = card_path(solver_id, cards_dir)
    raw_bytes = path.read_bytes()
    raw_sha = hashlib.sha256(raw_bytes).hexdigest()
    per_arm = {}
    for arm in arms:
        if arm in CARD_ARMS:
            rendered = render_skill_md(solver_id, arm, skill_name=skill_name, solver_name=solver_name,
                                       cards_dir=cards_dir)
            per_arm[arm] = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    return path, raw_sha, per_arm
