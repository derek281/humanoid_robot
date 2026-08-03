#!/usr/bin/env python3

"""
Owned process-group manager for Layer 03-04.29.

Each managed launch receives a private process group. Cleanup targets only
that group, preventing duplicate ROS nodes and avoiding broad pkill commands.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Sequence

from layer_03_04_29_runner import RuntimeHarness, run_controlled


def process_is_active(pid: int) -> bool:
    """
    Return True only when a process exists and is not a zombie.

    Reading /proc avoids treating a zombie as a healthy running process.
    """

    stat_path = Path(f"/proc/{pid}/stat")

    try:
        fields = stat_path.read_text(
            encoding="utf-8"
        ).split()
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        return False

    if len(fields) < 3:
        return False

    state = fields[2]
    return state != "Z"


def wait_until_inactive(
    pid: int,
    timeout_sec: float,
) -> bool:
    """Wait until a process disappears or becomes a zombie."""

    deadline = time.monotonic() + timeout_sec

    while time.monotonic() < deadline:
        if not process_is_active(pid):
            return True

        time.sleep(0.05)

    return not process_is_active(pid)


def stop_single_process(
    process: subprocess.Popen[str],
) -> None:
    """Stop one non-owned test process."""

    if process.poll() is not None:
        return

    process.terminate()

    try:
        process.wait(timeout=2.0)
        return
    except subprocess.TimeoutExpired:
        pass

    process.kill()
    process.wait(timeout=2.0)


@dataclass
class OwnedProcessGroup:
    """
    One command and every child process created by it.

    The command is started in a new session. On Linux, the session leader's
    PID is also its process-group ID.
    """

    name: str
    command: Sequence[str]
    cwd: Path | None = None
    log_path: Path | None = None

    process: subprocess.Popen[str] | None = None
    pgid: int | None = None
    _log_handle: IO[str] | None = None

    @property
    def pid(self) -> int | None:
        """Return the owned leader PID."""

        if self.process is None:
            return None

        return self.process.pid

    def start(self) -> int:
        """Start the command in a private session and process group."""

        if (
            self.process is not None
            and self.process.poll() is None
        ):
            raise RuntimeError(
                f"{self.name} is already running"
            )

        if not self.command:
            raise ValueError(
                f"{self.name} has an empty command"
            )

        output_target: int | IO[str]

        if self.log_path is None:
            output_target = subprocess.DEVNULL
        else:
            self.log_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            self._log_handle = self.log_path.open(
                "w",
                encoding="utf-8",
            )

            output_target = self._log_handle

        try:
            self.process = subprocess.Popen(
                [str(item) for item in self.command],
                cwd=(
                    str(self.cwd)
                    if self.cwd is not None
                    else None
                ),
                stdout=output_target,
                stderr=subprocess.STDOUT,
                text=True,
                start_new_session=True,
            )

            time.sleep(0.10)

            if self.process.poll() is not None:
                return_code = self.process.returncode
                self._close_log()

                raise RuntimeError(
                    f"{self.name} stopped during startup "
                    f"with exit code {return_code}"
                )

            self.pgid = os.getpgid(self.process.pid)

            if self.pgid != self.process.pid:
                self.stop()

                raise RuntimeError(
                    f"{self.name} did not become its own "
                    "process-group leader"
                )

            if self.pgid == os.getpgrp():
                self.stop()

                raise RuntimeError(
                    f"{self.name} unexpectedly shares the "
                    "current terminal process group"
                )

            print(
                f"STARTED: {self.name}: "
                f"PID={self.process.pid}, PGID={self.pgid}",
                flush=True,
            )

            return self.process.pid

        except Exception:
            self._close_log()
            raise

    def is_running(self) -> bool:
        """Return whether the owned leader is active."""

        return (
            self.process is not None
            and self.process.poll() is None
            and process_is_active(self.process.pid)
        )

    def stop(
        self,
        sigint_timeout_sec: float = 5.0,
        sigterm_timeout_sec: float = 3.0,
    ) -> int | None:
        """
        Stop the owned process group.

        Shutdown order:
        1. SIGINT
        2. SIGTERM
        3. SIGKILL
        """

        if self.process is None:
            self._close_log()
            return None

        if self.process.poll() is not None:
            return_code = self.process.returncode
            self._close_log()
            return return_code

        if self.pgid is None:
            self.pgid = os.getpgid(self.process.pid)

        if self.pgid == os.getpgrp():
            raise RuntimeError(
                f"refusing to signal the current terminal "
                f"process group for {self.name}"
            )

        shutdown_steps = [
            (
                signal.SIGINT,
                sigint_timeout_sec,
                "SIGINT",
            ),
            (
                signal.SIGTERM,
                sigterm_timeout_sec,
                "SIGTERM",
            ),
            (
                signal.SIGKILL,
                2.0,
                "SIGKILL",
            ),
        ]

        for shutdown_signal, timeout_sec, label in shutdown_steps:
            if self.process.poll() is not None:
                break

            print(
                f"STOPPING: {self.name}: "
                f"{label} -> PGID {self.pgid}",
                flush=True,
            )

            try:
                os.killpg(
                    self.pgid,
                    shutdown_signal,
                )
            except ProcessLookupError:
                pass

            try:
                self.process.wait(
                    timeout=timeout_sec
                )
                break
            except subprocess.TimeoutExpired:
                continue

        if self.process.poll() is None:
            raise RuntimeError(
                f"{self.name} process group did not stop"
            )

        return_code = self.process.returncode

        print(
            f"STOPPED: {self.name}: "
            f"exit_code={return_code}",
            flush=True,
        )

        self._close_log()
        return return_code

    def _close_log(self) -> None:
        """Close the managed log file once."""

        if self._log_handle is not None:
            self._log_handle.close()
            self._log_handle = None


def worker_main(child_pid_file: Path) -> int:
    """
    Test worker that creates one child process.

    The worker and its child inherit the same owned process group.
    """

    child = subprocess.Popen(
        [
            sys.executable,
            "-c",
            (
                "import time\n"
                "time.sleep(300)\n"
            ),
        ],
        text=True,
    )

    child_pid_file.write_text(
        str(child.pid),
        encoding="utf-8",
    )

    print(
        f"WORKER_READY: parent={os.getpid()}, "
        f"child={child.pid}, pgid={os.getpgrp()}",
        flush=True,
    )

    try:
        while True:
            time.sleep(1.0)

    except KeyboardInterrupt:
        print(
            "WORKER_RECEIVED_SIGINT",
            flush=True,
        )
        return 130

    finally:
        if child.poll() is None:
            child.terminate()

        try:
            child.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=2.0)


def owned_group_self_test(
    harness: RuntimeHarness,
) -> None:
    """
    Prove that owned cleanup stops a complete process tree but leaves an
    unrelated process untouched.
    """

    temporary_root = Path(
        tempfile.mkdtemp(
            prefix="layer_03_04_29_owned_group_"
        )
    )

    harness.register_cleanup(
        "remove self-test directory",
        lambda: shutil.rmtree(
            temporary_root,
            ignore_errors=True,
        ),
    )

    unrelated_process = subprocess.Popen(
        [
            sys.executable,
            "-c",
            (
                "import time\n"
                "time.sleep(300)\n"
            ),
        ],
        text=True,
        start_new_session=True,
    )

    harness.register_cleanup(
        "stop unrelated self-test process",
        lambda: stop_single_process(
            unrelated_process
        ),
    )

    script_path = Path(__file__).resolve()
    child_pid_file = temporary_root / "child.pid"
    worker_log = temporary_root / "worker.log"

    owned_group = OwnedProcessGroup(
        name="owned self-test group",
        command=[
            sys.executable,
            str(script_path),
            "--worker",
            "--child-pid-file",
            str(child_pid_file),
        ],
        log_path=worker_log,
    )

    owned_group.start()

    harness.register_cleanup(
        "stop owned self-test group",
        owned_group.stop,
    )

    deadline = time.monotonic() + 5.0

    while (
        time.monotonic() < deadline
        and not child_pid_file.is_file()
    ):
        time.sleep(0.05)

    harness.gate(
        "R4_CHILD_PID_FILE_GATE",
        child_pid_file.is_file(),
        "worker did not report its child PID",
    )

    child_pid = int(
        child_pid_file.read_text(
            encoding="utf-8"
        ).strip()
    )

    parent_pid = owned_group.pid

    harness.gate(
        "R4_PARENT_PID_GATE",
        parent_pid is not None,
        "owned parent PID is missing",
    )

    assert parent_pid is not None

    harness.gate(
        "R4_PARENT_ACTIVE_GATE",
        process_is_active(parent_pid),
        f"owned parent PID {parent_pid} is not active",
    )

    harness.gate(
        "R4_CHILD_ACTIVE_GATE",
        process_is_active(child_pid),
        f"owned child PID {child_pid} is not active",
    )

    parent_pgid = os.getpgid(parent_pid)
    child_pgid = os.getpgid(child_pid)

    harness.require_equal(
        "R4_PARENT_GROUP_OWNERSHIP_GATE",
        parent_pgid,
        parent_pid,
    )

    harness.require_equal(
        "R4_CHILD_GROUP_MEMBERSHIP_GATE",
        child_pgid,
        parent_pgid,
    )

    harness.gate(
        "R4_TERMINAL_ISOLATION_GATE",
        parent_pgid != os.getpgrp(),
        "owned group shares the test terminal process group",
    )

    harness.gate(
        "R4_UNRELATED_PRESTOP_GATE",
        process_is_active(
            unrelated_process.pid
        ),
        "unrelated test process stopped before cleanup",
    )

    owned_group.stop()

    parent_stopped = wait_until_inactive(
        parent_pid,
        timeout_sec=3.0,
    )

    child_stopped = wait_until_inactive(
        child_pid,
        timeout_sec=3.0,
    )

    harness.gate(
        "R4_PARENT_STOP_GATE",
        parent_stopped,
        f"owned parent PID {parent_pid} remains active",
    )

    harness.gate(
        "R4_CHILD_STOP_GATE",
        child_stopped,
        f"owned child PID {child_pid} remains active",
    )

    harness.gate(
        "R4_UNRELATED_SURVIVAL_GATE",
        process_is_active(
            unrelated_process.pid
        ),
        "owned cleanup stopped an unrelated process",
    )

    print(
        "REPAIR 03-04.29-R4 OWNED PROCESS GROUP GATE: PASS",
        flush=True,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(
        description=(
            "Owned process-group utility for "
            "Layer 03-04.29"
        )
    )

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--self-test",
        action="store_true",
        help=(
            "verify owned process-group startup "
            "and shutdown"
        ),
    )

    mode.add_argument(
        "--worker",
        action="store_true",
        help=argparse.SUPPRESS,
    )

    parser.add_argument(
        "--child-pid-file",
        type=Path,
        help=argparse.SUPPRESS,
    )

    return parser.parse_args()


def main() -> int:
    """Program entry point."""

    arguments = parse_arguments()

    if arguments.worker:
        if arguments.child_pid_file is None:
            print(
                "FAIL: --child-pid-file is required "
                "with --worker",
                file=sys.stderr,
            )
            return 2

        return worker_main(
            arguments.child_pid_file
        )

    if arguments.self_test:
        return run_controlled(
            owned_group_self_test
        )

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
