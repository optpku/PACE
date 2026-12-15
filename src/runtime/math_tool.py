"""One disposable, deny-by-default macOS math process per Direct API tool call."""

from __future__ import annotations

import ctypes
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import sysconfig
import tempfile
import time

from pace.artifacts.workspace import INDEPENDENT_REVIEW_ROLES
from pace.runtime.chat_http import remaining_seconds
from pace.runtime.processes import tracked_model_process


MATH_ROLES = INDEPENDENT_REVIEW_ROLES | {
    "RESEARCH", "WHOLE_PROVER", "COUNTEREXAMPLE_EXPLORER",
    "RCI_CONJECTURE_EXPLORER", "RCI_MECHANISM_EXPLORER",
    "RCI_CANDIDATE_CRITIC", "RCI_MECHANISM_CRITIC",
    "RCI_BLIND_PROVER_PROBE", "RCI_REFUTE_PROVER_PROBE",
}
OUTPUT_BYTES = 24_000
MAX_RSS = 768 * 1024**2
LIB = Path(sysconfig.get_path("purelib")).resolve()


def available() -> bool:
    # Never substitute an unsandboxed interpreter on an unsupported platform.
    return sys.platform == "darwin" and all((LIB / name).is_dir() for name in ("sympy", "mpmath"))


def _profile() -> str:
    paths = [Path(sysconfig.get_path("stdlib")).resolve(), LIB / "sympy", LIB / "mpmath",
             Path("/usr/lib"), Path("/System/Library")]
    roots = " ".join(f"(subpath {json.dumps(str(p), ensure_ascii=False)})" for p in paths)
    return (
        "(version 1)(deny default)(allow sysctl-read)"
        f"(allow file-read* file-map-executable {roots} "
        f'(literal {json.dumps(str(LIB), ensure_ascii=False)}) '
        '(literal "/dev/urandom")(literal "/dev/null"))'
    )


# -I -S skips cwd, startup hooks, user packages and any .pth files. Load the OS
# policy before compiling model code. No inherited keys, workspace or shell.
_BOOT = """
import ctypes, json, resource, sys
policy, libs, seconds, code = json.load(sys.stdin)
sys.path.append(libs)
resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
err = ctypes.c_char_p()
sandbox = ctypes.CDLL('/usr/lib/libsandbox.1.dylib')
if sandbox.sandbox_init(policy.encode(), 0, ctypes.byref(err)) != 0:
    sys.exit('macOS sandbox unavailable')
exec(compile(code, '<experiment>', 'exec'), {'__name__': '__main__'})
"""


def run_python(code: str, *, timeout_seconds=15, deadline=None, root=None) -> dict:
    if not available():
        raise ValueError("isolated Python requires macOS and the PACE math extra")
    if not isinstance(code, str) or not code.strip() or len(code.encode()) > 64_000:
        raise ValueError("supply 1 to 64000 bytes of Python code")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
        raise ValueError("timeout_seconds must be an integer from 1 to 30")
    # Darwin does not enforce RLIMIT_AS reliably. Monitor resident memory
    # externally via PROC_PIDTASKINFO (virtual size, resident size, ...).
    proc_info = ctypes.CDLL("/usr/lib/libproc.dylib").proc_pidinfo
    info = (ctypes.c_uint64 * 12)()
    started = time.monotonic()
    stop = started + timeout_seconds
    output = bytearray()
    reason = ""
    with tempfile.TemporaryDirectory(prefix="pace-math-") as cwd:
        source = Path(cwd) / "input"
        source.write_text(json.dumps([_profile(), str(LIB), timeout_seconds, code]))
        with source.open("rb") as feed, subprocess.Popen(
            [str(Path(sys.executable).resolve()), "-I", "-B", "-S", "-u", "-c", _BOOT],
            cwd=cwd, stdin=feed, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env={"HOME": cwd, "TMPDIR": cwd, "LC_ALL": "C", "PYTHONUTF8": "1"},
            start_new_session=True, close_fds=True,
        ) as child, selectors.DefaultSelector() as selector, (
            tracked_model_process(root, child, kind="math") if root else nullcontext()
        ) as cancelled:
            if child.stdout is None:
                raise RuntimeError("computation process started without an output pipe")
            selector.register(child.stdout, selectors.EVENT_READ)
            try:
                while True:
                    if cancelled is not None and cancelled.is_set():
                        raise KeyboardInterrupt()
                    left = stop - time.monotonic()
                    budget = remaining_seconds(deadline)
                    if left <= 0:
                        reason = "timeout"
                        break
                    if proc_info(child.pid, 4, 0, info, ctypes.sizeof(info)) > 0 and info[1] > MAX_RSS:
                        reason = "memory_limit"
                        break
                    if selector.select(min(0.05, left, budget or left)):
                        block = os.read(child.stdout.fileno(), 8192)
                        if not block:
                            if child.poll() is not None:
                                break
                            selector.unregister(child.stdout)
                            continue
                        output.extend(block)
                        if len(output) > OUTPUT_BYTES:
                            reason = "output_limit"
                            break
                    elif child.poll() is not None and not selector.get_map():
                        break
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait()
    return {
        "status": reason or ("ok" if child.returncode == 0 else "failed"),
        "exit_code": child.returncode,
        "output": output[:OUTPUT_BYTES].decode("utf-8", "replace"),
        "truncated": len(output) > OUTPUT_BYTES,
        "code_sha256": hashlib.sha256(code.encode()).hexdigest(),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "authority": "EXPERIMENT_ONLY",
    }
