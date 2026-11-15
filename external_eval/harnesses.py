"""How each coding agent is started headless, where it finds project skills, and what its
transcript says about the session.

Claude Code is the only one set up. Its flags are those `claude --help` lists for 2.1.286:
the session has file tools, one shell and skills, edits inside the workspace are accepted,
`./run-submission` is the one shell command allowed, anything else that would ask is
denied, and only the workspace's own settings load, so the user's instructions, hooks,
skills and MCP servers stay out of both arms. The first event of each transcript names what
did load, and its last one what was denied; `summary` keeps both.
"""
import json
import re
import shutil


class Claude:
    name = "claude"
    skill_folder = ".claude/skills"
    # What a person may set on purpose for the sessions of a run.
    KEPT_VARIABLES = {"CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_USE_BEDROCK",
                      "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY"}
    # Files, one shell and skills: no web, no subagents, no second shell, in either arm.
    TOOLS = "Bash,Read,Write,Edit,Glob,Grep,Skill"

    def environment(self, environment):
        """The environment a session starts in. A runner started from inside a Claude Code
        session inherits that session's own variables (its mode, its sockets, its endpoint),
        and a child that saw them would not be the session a terminal starts. They are
        dropped, so the child uses the CLI's own login and defaults."""
        if "CLAUDECODE" not in environment:
            return dict(environment)
        return {key: value for key, value in environment.items()
                if key in self.KEPT_VARIABLES
                or not (key.startswith(("CLAUDE_", "CLAUDECODE")) or key == "ANTHROPIC_BASE_URL")}

    def command(self, model, extra=()):
        """The command line; the prompt goes to its standard input."""
        executable = shutil.which("claude") or "claude"
        return [executable, "--print", "--model", model, "--output-format", "stream-json", "--verbose",
                "--include-hook-events", "--tools", self.TOOLS,
                "--permission-mode", "acceptEdits", "--permission-prompts", "none",
                "--allowedTools", "Bash(./run-submission*)",
                "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence", *extra]

    def failure(self, record):
        """Why a session says nothing about the agent, or None when the model did run:
        a login that expired, a usage limit, an API error. Such a trial gets no verdict."""
        result = record.get("result")
        if result is None:
            return None if record.get("timed_out") else f"The session ended without a result (exit code {record.get('exit_code')})"
        usage = result.get("usage") or {}
        if result.get("terminal_reason") == "api_error" or (
                result.get("is_error") and not usage.get("input_tokens") and not usage.get("output_tokens")):
            return str(result.get("result") or result.get("terminal_reason") or "The session failed before the model ran")
        return None

    def version(self):
        return _version([shutil.which("claude") or "claude", "--version"])

    def summary(self, transcript):
        """What a stream-json transcript shows: what loaded, cost, turns, and whether the
        session opened a skill."""
        found = {"loaded": None, "result": None, "skill_used": False, "hook_events": 0}
        for line in transcript.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if "hook" in f"{event.get('type')} {event.get('subtype')}".lower():
                found["hook_events"] += 1
            if event.get("type") == "system" and event.get("subtype") == "init":
                found["loaded"] = {key: event.get(key) for key in ("model", "tools", "skills", "mcp_servers", "plugins",
                                                                   "permissionMode")}
            elif event.get("type") == "result":
                found["result"] = {key: event.get(key) for key in (
                    "subtype", "is_error", "terminal_reason", "result", "num_turns", "duration_ms", "total_cost_usd",
                    "usage", "permission_denials")}
                if isinstance(found["result"]["result"], str):
                    found["result"]["result"] = found["result"]["result"][-2000:]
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
