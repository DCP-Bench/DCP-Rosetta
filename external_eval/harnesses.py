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
    # The one command that runs anything, in the forms agents write it. A session that is
    # refused once is told not to retry, and then hands in code it never ran.
    ALLOWED = ("Bash(./run-submission*)", "Bash(sh ./run-submission*)", "Bash(bash ./run-submission*)",
               "Bash(sh run-submission*)", "Bash(bash run-submission*)")
    WINDOWS_PATH = re.compile(r"[A-Za-z]:[\\/][^\s\"'|;&<>()]*")
    POSIX_PATH = re.compile(r"(?<![\w.:\\/])/(?:[\w.@+-]+/)+[\w.@+-]*")

    def environment(self, environment):
        """The environment a session starts in. A runner started from inside a Claude Code
        session inherits that session's own variables (its mode, its sockets, its endpoint),
        and a child that saw them would not be the session a terminal starts. They are
        dropped, so the child uses the CLI's own login and defaults."""
        if "CLAUDECODE" not in environment:
            cleaned = dict(environment)
        else:
            cleaned = {key: value for key, value in environment.items()
                       if key in self.KEPT_VARIABLES
                       or not (key.startswith(("CLAUDE_", "CLAUDECODE")) or key == "ANTHROPIC_BASE_URL")}
        cleaned["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        return cleaned

    def command(self, model, extra=()):
        """The command line; the prompt goes to its standard input."""
        executable = shutil.which("claude") or "claude"
        return [executable, "--print", "--model", model, "--output-format", "stream-json", "--verbose",
                "--include-hook-events", "--tools", self.TOOLS,
                "--permission-mode", "acceptEdits", "--permission-prompts", "none",
                "--allowedTools", *self.ALLOWED,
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

    def outside(self, workspace, text):
        """The absolute paths in `text` that are not under `workspace`."""
        def plain(path):
            path = path.replace("\\", "/").rstrip("/.,:")
            if re.match(r"/[A-Za-z]/", path):          # Git Bash writes C:/x as /c/x
                path = f"{path[1]}:{path[2:]}"
            return path.lower() if re.match(r"[A-Za-z]:", path) else path

        root = plain(str(workspace))
        paths = {plain(match) for pattern in (self.WINDOWS_PATH, self.POSIX_PATH) for match in pattern.findall(text)}
        # The CLI writes a long tool result to a file of its own and the session reads it back there.
        own = re.compile(r"/(?:\.claude|claude-config)/projects/[^/]+/(?:[^/]+/tool-results|memory)(/|$)")
        return sorted(path for path in paths if path != "/dev/null" and path != root
                      and not path.startswith(root + "/") and not own.search(path))

    def summary(self, transcript, workspace=None):
        """What a stream-json transcript shows: what loaded, cost, turns, whether the session
        opened a skill, and which paths outside `workspace` its tool calls named."""
        found = {"loaded": None, "result": None, "skill_used": False, "skills_opened": [], "hook_events": 0,
                 "outside_paths": []}
        named, opened = set(), set()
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
                        values = block.get("input") or {}
                        if block.get("name") == "Skill" and isinstance(values.get("skill"), str):
                            opened.add(values["skill"])
                        for value in values.values():
                            if isinstance(value, str):
                                opened.update(re.findall(r"skills[/\\]+([\w.-]+)[/\\]+SKILL\.md", value))
                        if workspace is not None:
                            for key in ("file_path", "path", "command", "pattern"):
                                if isinstance(values.get(key), str):
                                    named.update(self.outside(workspace, values[key]))
        found["outside_paths"] = sorted(named)[:40]
        found["skills_opened"] = sorted(opened)
        # The solver skills are the ones named dcp-*; a built-in skill the CLI ships does not count.
        found["skill_used"] = any(name.startswith("dcp-") for name in opened)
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
