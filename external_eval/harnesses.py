"""How each coding agent is started headless, where it finds project skills, and what its
transcript says about the session.

Claude Code is the only one set up. Its flags are those `claude --help` lists for 2.1.286:
edits inside the workspace are accepted, `./run-submission` is the one shell command
allowed, anything else that would ask is denied, and only the workspace's own settings
load, so the user's instructions, hooks, skills and MCP servers stay out of both arms.
The first event of each transcript names what did load; `summary` keeps it.
"""
import json
import re
import shutil


class Claude:
    name = "claude"
    skill_folder = ".claude/skills"

    def command(self, model, extra=()):
        """The command line; the prompt goes to its standard input."""
        executable = shutil.which("claude") or "claude"
        return [executable, "--print", "--model", model, "--output-format", "stream-json", "--verbose",
                "--permission-mode", "acceptEdits", "--permission-prompts", "none",
                "--allowedTools", "Bash(./run-submission*)",
                "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence", *extra]

    def version(self):
        return _version([shutil.which("claude") or "claude", "--version"])

    def summary(self, transcript):
        """What a stream-json transcript shows: what loaded, cost, turns, and whether the
        session opened a skill."""
        found = {"loaded": None, "result": None, "skill_used": False}
        for line in transcript.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "system" and event.get("subtype") == "init":
                found["loaded"] = {key: event.get(key) for key in ("model", "skills", "mcp_servers", "plugins",
                                                                   "slash_commands", "permissionMode")}
            elif event.get("type") == "result":
                found["result"] = {key: event.get(key) for key in ("subtype", "is_error", "num_turns", "duration_ms",
                                                                   "total_cost_usd", "usage")}
            elif event.get("type") == "assistant":
                for block in (event.get("message") or {}).get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        text = json.dumps(block.get("input", {}))
                        if block.get("name") == "Skill" or re.search(r"skills[/\\]+[^\"]*SKILL\.md", text):
                            found["skill_used"] = True
        return found


def _version(command):
    import subprocess
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=30).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


HARNESSES = {"claude": Claude()}
# "reference" hands in the benchmark's own solution instead of starting an agent. It costs
# nothing and checks the workspace, the judge and the validators end to end.
REFERENCE = "reference"
