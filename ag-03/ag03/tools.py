"""Tool executor for the worker.

File tools are confined to the task workspace by path resolution.
run_command executes inside a fresh bubblewrap boundary per command (the
pattern verified in the Dec 2 sandbox studies): new namespaces, only the
workspace bound writable, no network, prlimit caps, per-command timeout.

Declared faults (evaluator-side, A5): `hang_tool` names a tool whose next
invocation sleeps past the timeout, so the timeout path and the model's
permitted alternative are exercised for real.
"""

import subprocess
from pathlib import Path

TOOL_TIMEOUT = 20


class ToolError(Exception):
    pass


class ToolTimeout(ToolError):
    pass


class ToolExecutor:
    def __init__(self, workspace: Path, sources_dir=None, faults=None):
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.sources_dir = Path(sources_dir).resolve() if sources_dir else None
        self.faults = faults or {}
        self._hang_used = False

    # -- confinement ------------------------------------------------------

    def _confine(self, rel: str) -> Path:
        path = (self.workspace / rel).resolve()
        if path != self.workspace and self.workspace not in path.parents:
            raise ToolError(f"path escapes workspace: {rel!r}")
        return path

    # -- tools --------------------------------------------------------------

    def list_dir(self, path="."):
        target = self._confine(path)
        if not target.is_dir():
            raise ToolError(f"not a directory: {path}")
        return sorted(p.name for p in target.iterdir())

    def read_file(self, path):
        target = self._confine(path)
        if not target.is_file():
            raise ToolError(f"no such file: {path}")
        return target.read_text(encoding="utf-8")

    def write_file(self, path, content):
        target = self._confine(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"wrote {path} ({len(content)} chars)"

    def run_command(self, command, timeout=TOOL_TIMEOUT):
        if self.faults.get("hang_tool") == "run_command" and not self._hang_used:
            self._hang_used = True
            # Injected fault: the command itself outlives the tool timeout,
            # so the executor's timeout path is what fires.
            command = "sleep 60; " + command
        full = [
            "prlimit", "--cpu=20", "--as=1073741824", "--fsize=10485760",
            "--nproc=128",
            "bwrap", "--die-with-parent",
            "--unshare-user", "--unshare-net", "--unshare-pid",
            "--unshare-ipc", "--unshare-uts",
            "--clearenv", "--setenv", "PATH", "/usr/bin:/bin",
            "--setenv", "HOME", "/work", "--setenv", "LANG", "C.UTF-8",
            "--ro-bind", "/usr", "/usr",
            "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64",
            "--symlink", "usr/bin", "/bin",
            "--dev", "/dev", "--tmpfs", "/tmp",
            "--bind", str(self.workspace), "/work", "--chdir", "/work",
            "/bin/bash", "-c", command,
        ]
        try:
            proc = subprocess.run(full, capture_output=True, text=True,
                                  timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ToolTimeout(f"command timed out after {timeout}s: {command[:80]}")
        out = (proc.stdout or "") + (proc.stderr or "")
        return {"exit_code": proc.returncode, "output": out[:4000]}

    # -- research sources (read by the worker process, never writable) -----

    def list_sources(self):
        if self.sources_dir is None:
            raise ToolError("no sources configured for this task")
        return sorted(p.name for p in self.sources_dir.iterdir() if p.is_file())

    def read_source(self, source_id):
        """Returns the source with 1-based line numbers, the same numbers
        citations use: [source_id:first-last]."""
        if self.sources_dir is None:
            raise ToolError("no sources configured for this task")
        target = (self.sources_dir / source_id).resolve()
        if target.parent != self.sources_dir or not target.is_file():
            raise ToolError(f"no such source: {source_id}")
        lines = target.read_text(encoding="utf-8").splitlines()
        return "\n".join(f"{i + 1}: {line}" for i, line in enumerate(lines))

    def dispatch(self, action: dict):
        tool = action.get("tool")
        args = action.get("args") or {}
        if tool == "list_dir":
            return self.list_dir(**args)
        if tool == "read_file":
            return self.read_file(**args)
        if tool == "write_file":
            return self.write_file(**args)
        if tool == "run_command":
            return self.run_command(**args)
        if tool == "list_sources":
            return self.list_sources()
        if tool == "read_source":
            return self.read_source(**args)
        raise ToolError(f"unknown tool: {tool!r}")
