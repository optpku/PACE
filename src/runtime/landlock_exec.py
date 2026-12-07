"""Apply a file allowlist in a child, then replace it with the owned tool process."""

from __future__ import annotations

import ctypes
import json
import os
import platform
import sys

EXECUTE = 1 << 0
WRITE_FILE = 1 << 1
READ_FILE = 1 << 2
READ_DIR = 1 << 3
REMOVE_DIR = 1 << 4
REMOVE_FILE = 1 << 5
MAKE_DIR = 1 << 7
MAKE_REG = 1 << 8
MAKE_SOCK = 1 << 9
MAKE_SYM = 1 << 12
REFER = 1 << 13
TRUNCATE = 1 << 14
READ_TREE = READ_FILE | READ_DIR
RUN_TREE = READ_TREE | EXECUTE
# Reparenting requires both parent directories to be writable under Landlock.
WRITE_TREE = (
    WRITE_FILE | TRUNCATE | REMOVE_DIR | REMOVE_FILE | MAKE_DIR | MAKE_REG | MAKE_SOCK | MAKE_SYM | REFER
)
HANDLED_FS = (1 << 15) - 1
SETUP_FAILED = 125


class PathBeneath(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("access", ctypes.c_uint64), ("fd", ctypes.c_int32)]


def _restrict(rules: list[tuple[str, int]]) -> None:
    if sys.platform != "linux" or platform.machine() not in {"x86_64", "aarch64"}:
        raise OSError("PACE restricted roles require Linux Landlock on x86_64 or aarch64")
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long

    def checked(result: int) -> int:
        if result < 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        return result

    # Linux UAPI on the two architectures above.
    create_ruleset, add_rule, restrict_self = 444, 445, 446
    abi = checked(libc.syscall(create_ruleset, None, 0, 1))
    if abi < 3:
        raise OSError("PACE restricted roles require Landlock ABI 3 or newer")
    mask = ctypes.c_uint64(HANDLED_FS)
    ruleset = checked(libc.syscall(create_ruleset, ctypes.byref(mask), ctypes.sizeof(mask), 0))
    try:
        for path, access in rules:
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathBeneath(access, fd)
                checked(libc.syscall(add_rule, ruleset, 1, ctypes.byref(rule), 0))
            finally:
                os.close(fd)
        checked(libc.prctl(38, 1, 0, 0, 0))  # PR_SET_NO_NEW_PRIVS
        checked(libc.syscall(restrict_self, ruleset, 0))
    finally:
        os.close(ruleset)


if __name__ == "__main__":
    try:
        _restrict(json.loads(sys.argv[1]))
        os.execv(sys.argv[2], sys.argv[2:])
    except OSError as exc:
        print(f"PACE restricted role could not start: {exc}", file=sys.stderr)
        sys.exit(SETUP_FAILED)
