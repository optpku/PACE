"""Filesystem views for independent reviewers and statement-only probes."""

from __future__ import annotations

import errno
import json
import os
import shutil
import stat
import sys
import tempfile
from collections.abc import Iterable
from contextlib import ExitStack, contextmanager
from pathlib import Path, PureWindowsPath

from pace.artifacts.workspace import (
    INDEPENDENT_REVIEW_ROLES,
    is_rci_critic_material,
    path_has_symlink_component,
)
from pace.runtime import landlock_exec

BLIND_PROBE_ROLES = frozenset({"RCI_BLIND_PROVER_PROBE", "RCI_REFUTE_PROVER_PROBE"})
ISOLATED_ROLES = INDEPENDENT_REVIEW_ROLES | BLIND_PROBE_ROLES


def readable_role_ref(role: str, path: Path) -> bool:
    if role in INDEPENDENT_REVIEW_ROLES:
        return not is_rci_critic_material(path)
    if role in BLIND_PROBE_ROLES:
        return (
            not {"memory", "history"}.intersection(path.parts)
            and path.name not in {"problem.md", "request.md", "history.json", "session.json"}
            and (not is_rci_critic_material(path) or path.name == "probe_task.md")
        )
    return True


class RoleView:
    """Copy declared materials and publish only regular files in output scope."""

    def __init__(
        self,
        directory: Path,
        *,
        workdir: Path,
        role: str,
        inputs: Iterable[str],
        outputs: Iterable[str],
        output_dirs: Iterable[str],
        protocol_files: Iterable[Path],
    ) -> None:
        directory = directory.resolve()
        self.root = directory / "workspace"
        self.root.mkdir()
        self.workdir = workdir
        self.role = role
        self.scratch = directory / "scratch"
        self.scratch.mkdir()
        self.response = self.scratch / "response.txt"
        self.outputs = tuple(dict.fromkeys(self._ref(raw) for raw in outputs if raw))
        self.output_dirs = tuple(dict.fromkeys(self._ref(raw) for raw in output_dirs if raw))
        readable = {
            path for raw in inputs if raw
            if readable_role_ref(role, path := self._ref(raw))
        }
        protocol = {self._ref(path) for path in protocol_files}
        for path in sorted(readable | protocol):
            source = self._safe_path(workdir, path)
            if not source.is_file():
                if path in protocol:
                    raise PermissionError(f"Restricted role is missing its protocol file: {path}")
                continue
            if path in self.outputs or any(path.is_relative_to(folder) for folder in self.output_dirs):
                raise PermissionError(f"Restricted role input is also declared writable: {path}")
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if path in protocol:
                target.write_text(self.rebase(source.read_text(encoding="utf-8")), encoding="utf-8")
            else:
                shutil.copyfile(source, target)
            target.chmod(0o444)
        for folder in self.output_dirs:
            self._output_target(folder)
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        for path in self.outputs:
            self._output_target(path)
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch(exist_ok=False)

    def rebase(self, text: str) -> str:
        return (
            text.replace(str(self.workdir) + "/", str(self.root) + "/")
            .replace(f"`{self.workdir}`", f"`{self.root}`")
        )

    def _ref(self, raw: str | Path) -> Path:
        path = Path(raw)
        if path.is_absolute() and path.is_relative_to(self.workdir):
            path = path.relative_to(self.workdir)
        if (
            not path.parts or path.is_absolute() or ".." in path.parts
            or PureWindowsPath(path).drive or "\\" in str(path)
        ):
            raise PermissionError(f"Restricted role has an invalid workspace reference: {raw}")
        return path

    @staticmethod
    def _safe_path(root: Path, ref: Path) -> Path:
        path = root / ref
        if path_has_symlink_component(root, path):
            raise PermissionError(f"Restricted role reference contains a symlink: {ref}")
        return path

    def _output_target(self, ref: Path) -> Path:
        if not readable_role_ref(self.role, ref):
            raise PermissionError(f"Restricted role output crosses its evidence boundary: {ref}")
        return self._safe_path(self.workdir, ref)

    def command(
        self, cmd: list[str], environment: dict[str, str], *, home: Path
    ) -> tuple[list[str], dict[str, str]]:
        ll = landlock_exec
        interpreter = Path(sys.executable)
        python_bin = interpreter.parent
        aliases = ("python", "python3")
        # Preserve an existing virtual environment's entry points. Image aliases
        # may target remote-exec, which is unavailable to restricted roles.
        if any((python_bin / alias).resolve() != interpreter.resolve() for alias in aliases):
            python_bin = self.scratch / "bin"
            python_bin.mkdir()
            for alias in aliases:
                (python_bin / alias).symlink_to(interpreter)
        env = {
            **{key: value for key, value in environment.items() if not key.startswith("REMOTE_EXEC_")},
            "HOME": str(home),
            "PWD": str(self.root),
            "PATH": str(python_bin) + os.pathsep + (environment.get("PATH") or os.defpath),
            "TMPDIR": str(self.scratch),
            "XDG_CACHE_HOME": str(self.scratch / "cache"),
            "PYTHONPYCACHEPREFIX": str(self.scratch / "pycache"),
        }
        path = env.get("PATH")
        executable = shutil.which(cmd[0], path=path)
        if executable is None:
            raise FileNotFoundError(f"Restricted role executable was not found: {cmd[0]}")
        rules: dict[Path, int] = {}

        def grant(candidate: str | Path, rights: int, *, runtime: bool = False) -> None:
            location = Path(candidate).resolve()
            if not location.exists():
                return
            if runtime and (location.is_relative_to(self.workdir) or self.workdir.is_relative_to(location)):
                raise PermissionError("Restricted role runtime overlaps the run workspace")
            if not location.is_dir():
                rights &= ll.EXECUTE | ll.READ_FILE | ll.WRITE_FILE | ll.TRUNCATE
            rules[location] = rules.get(location, 0) | rights

        grant(self.root, ll.READ_TREE)
        for location in (home, self.scratch, *(self.root / path for path in self.output_dirs)):
            grant(location, ll.RUN_TREE | ll.WRITE_TREE)
        for ref in self.outputs:
            grant(self.root / ref, ll.WRITE_FILE | ll.TRUNCATE)
        for location in ("/bin", "/usr/bin", "/lib", "/lib64", "/usr/lib", "/usr/local/lib"):
            grant(location, ll.RUN_TREE, runtime=True)
        for location in (
            "/dev/urandom", "/dev/random", "/etc/passwd", "/etc/group", "/etc/hosts",
            "/etc/nsswitch.conf", "/etc/resolv.conf", "/etc/ssl/certs", "/etc/ssl/openssl.cnf",
            "/etc/ld.so.cache",
            "/usr/share/zoneinfo", "/usr/share/ca-certificates", "/usr/share/locale",
            Path(sys.prefix) / "pyvenv.cfg",
            Path(sys.base_prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "sitecustomize.py",
        ):
            grant(location, ll.READ_TREE, runtime=True)
        grant("/dev/null", ll.READ_FILE | ll.WRITE_FILE, runtime=True)
        grant(Path(sys.prefix) / "lib", ll.RUN_TREE, runtime=True)
        for location in (
            executable,
            sys.executable,
            shutil.which("node", path=path),
            shutil.which("apply_patch", path=path),
            shutil.which(env.get("NL_PROOF_REAL_CODEX", "codex"), path=path),
        ):
            if location:
                grant(location, ll.RUN_TREE, runtime=True)
        auth = home / "auth.json"
        if auth.is_symlink():
            grant(auth, ll.READ_FILE, runtime=True)
        if sys.platform == "darwin":
            grant(Path(sys.base_prefix) / "lib", ll.RUN_TREE, runtime=True)
            for name in ("codex-code-mode-host", "codex-exec-server"):
                grant(Path(executable).resolve().with_name(name), ll.RUN_TREE, runtime=True)
            return _mac_command(rules, executable, cmd[1:]), env
        policy = json.dumps([(str(location), rights) for location, rights in rules.items()])
        return [sys.executable, "-I", "-S", ll.__file__, policy, executable, *cmd[1:]], env

    def read_response(self) -> str:
        with self._open_output(self.scratch, Path(self.response.name)) as output:
            return output[0].read().decode("utf-8", errors="replace") if output else ""

    @staticmethod
    @contextmanager
    def _open_output(root: Path, ref: Path):
        """Use directory descriptors so a changed path cannot redirect a Host read."""
        with ExitStack() as opened:
            flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
            parent = os.open(root, flags)
            opened.callback(os.close, parent)
            try:
                for part in ref.parts[:-1]:
                    parent = os.open(part, flags, dir_fd=parent)
                    opened.callback(os.close, parent)
                fd = os.open(ref.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            except OSError as exc:
                if exc.errno == errno.ENOENT:
                    yield None  # An optional declared file was not produced.
                    return
                if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
                    raise PermissionError(f"Restricted role output contains a symlink or invalid directory: {ref}") from exc
                raise
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise PermissionError(f"Restricted role produced a non-regular or linked output: {ref}")
            yield stream, info.st_size

    def publish(self) -> None:
        candidates = {self.root / ref for ref in self.outputs}
        for ref in self.output_dirs:
            candidates.update(
                path for path in self._safe_path(self.root, ref).rglob("*")
                if path.is_symlink() or not path.is_dir()
            )
        copies: list[tuple[Path, Path]] = []
        with ExitStack() as pending:
            for source in sorted(candidates):
                ref = source.relative_to(self.root)
                with self._open_output(self.root, ref) as output:
                    if not output or not output[1]:
                        continue
                    original, _ = output
                    destination = self._output_target(ref)
                    if destination.exists() and not destination.is_file():
                        raise PermissionError(f"Restricted role output target is not a file: {ref}")
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    fd, name = tempfile.mkstemp(dir=destination.parent)
                    temporary = Path(name)
                    pending.callback(temporary.unlink, missing_ok=True)
                    with os.fdopen(fd, "wb") as stream:
                        shutil.copyfileobj(original, stream)
                    copies.append((temporary, destination))
            for temporary, destination in copies:
                temporary.replace(destination)

def _mac_command(rules: dict[Path, int], executable: str, args: list[str]) -> list[str]:
    """Apply the same declared role view to the CLI and its descendants on macOS."""
    ll = landlock_exec
    policy = [
        "(version 1)(deny default)",
        "(allow file-read-metadata process-fork sysctl-read mach-lookup ipc-posix-shm-read-data network-outbound)",
        "(allow signal (target self))",
        '(allow file-read-data (literal "/") (subpath "/private/etc/ssl") '
        '(literal "/private/etc/hosts") (literal "/private/etc/resolv.conf") '
        '(subpath "/private/var/db/timezone") (subpath "/usr/share/zoneinfo"))',
        '(allow file-read-data file-map-executable (subpath "/System/Library") (subpath "/usr/lib"))',
        '(allow file-read-data file-write-data (literal "/dev/null"))',
    ]
    for path, rights in rules.items():
        matcher = "subpath" if path.is_dir() else "literal"
        operations = []
        if rights & ll.READ_TREE:
            operations.append("file-read-data")
        if rights & ll.EXECUTE:
            operations.extend(("file-map-executable", "process-exec"))
        if rights & ll.WRITE_FILE:
            operations.append("file-write*" if path.is_dir() else "file-write-data")
        if operations:
            policy.append(f'(allow {" ".join(operations)} ({matcher} {json.dumps(str(path), ensure_ascii=False)}))')
    return ["/usr/bin/sandbox-exec", "-p", "\n".join(policy), executable, *args]
