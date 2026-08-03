#!/usr/bin/env python3

"""
Owned runtime-process registry for Layer 03-04.29.

Every long-running process must be started through RuntimeProcessRegistry.
The registry connects OwnedProcessGroup to RuntimeHarness so cleanup is
automatic, isolated, and executed in reverse startup order.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from layer_03_04_29_runner import RuntimeHarness, run_controlled
from owned_process_group import (
    OwnedProcessGroup,
    process_is_active,
    stop_single_process,
    wait_until_inactive,
)


@dataclass
class RuntimeProcessRegistry:
    """Registry of every process group owned by one runtime test."""

    harness: RuntimeHarness
    groups: list[OwnedProcessGroup] = field(
        default_factory=list
    )

    def start(
        self,
        *,
        name: str,
        command: Sequence[str],
        cwd: Path | None = None,
        log_path: Path | None = None,
    ) -> OwnedProcessGroup:
        """
        Start and automatically register one owned process group.

        Cleanup registration occurs immediately after successful startup.
        RuntimeHarness later executes these callbacks in reverse order.
        """

        group = OwnedProcessGroup(
            name=name,
            command=command,
            cwd=cwd,
            log_path=log_path,
        )

        group.start()
        self.groups.append(group)

        self.harness.register_cleanup(
            f"stop owned runtime group: {name}",
            group.stop,
        )

        return group

    def require_running(
        self,
        name: str,
        group: OwnedProcessGroup,
    ) -> None:
        """Require an owned process-group leader to remain active."""

        self.harness.gate(
            name,
            group.is_running(),
            (
                f"owned group {group.name!r} is not active; "
                f"pid={group.pid}, pgid={group.pgid}"
            ),
        )


def wait_for_child_pid(
    harness: RuntimeHarness,
    child_pid_file: Path,
    gate_name: str,
    timeout_sec: float = 5.0,
) -> int:
    """Wait for an owned worker to report its child PID."""

    deadline = time.monotonic() + timeout_sec

    while (
        time.monotonic() < deadline
        and not child_pid_file.is_file()
    ):
        time.sleep(0.05)

    harness.gate(
        gate_name,
        child_pid_file.is_file(),
        f"child PID file was not created: {child_pid_file}",
    )

    text = child_pid_file.read_text(
        encoding="utf-8"
    ).strip()

    harness.gate(
        f"{gate_name}_CONTENT",
        text.isdigit(),
        f"invalid child PID value: {text!r}",
    )

    return int(text)


def intentional_runtime_failure(
    harness: RuntimeHarness,
    evidence_directory: Path,
) -> None:
    """
    Start two process trees and deliberately fail.

    The harness must stop runtime B before runtime A. Code after the failed
    gate must remain unreachable.
    """

    evidence_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    registry = RuntimeProcessRegistry(harness)

    worker_script = (
        Path(__file__).resolve().parent
        / "owned_process_group.py"
    )

    harness.require_file(
        "R5_WORKER_SCRIPT_GATE",
        worker_script,
    )

    records: list[dict[str, int | str]] = []

    for identifier in ("A", "B"):
        child_pid_file = (
            evidence_directory
            / f"runtime_{identifier.lower()}_child.pid"
        )

        worker_log = (
            evidence_directory
            / f"runtime_{identifier.lower()}.log"
        )

        group = registry.start(
            name=f"runtime {identifier}",
            command=[
                sys.executable,
                str(worker_script),
                "--worker",
                "--child-pid-file",
                str(child_pid_file),
            ],
            log_path=worker_log,
        )

        child_pid = wait_for_child_pid(
            harness,
            child_pid_file,
            f"R5_RUNTIME_{identifier}_CHILD_FILE_GATE",
        )

        registry.require_running(
            f"R5_RUNTIME_{identifier}_ACTIVE_GATE",
            group,
        )

        harness.gate(
            f"R5_RUNTIME_{identifier}_CHILD_ACTIVE_GATE",
            process_is_active(child_pid),
            f"runtime {identifier} child {child_pid} is inactive",
        )

        assert group.pid is not None
        assert group.pgid is not None

        records.append(
            {
                "name": f"runtime {identifier}",
                "leader_pid": group.pid,
                "child_pid": child_pid,
                "pgid": group.pgid,
            }
        )

    evidence_file = evidence_directory / "owned_pids.json"

    evidence_file.write_text(
        json.dumps(records, indent=2),
        encoding="utf-8",
    )

    harness.gate(
        "R5_EVIDENCE_FILE_GATE",
        evidence_file.is_file(),
        "owned-process evidence file was not created",
    )

    harness.gate(
        "R5_INTENTIONAL_RUNTIME_GATE",
        False,
        (
            "intentional failure verifies reverse-order "
            "owned runtime cleanup"
        ),
    )

    print(
        "R5_AFTER_FAILURE_SHOULD_NOT_PRINT",
        flush=True,
    )


def self_test() -> int:
    """Run the registry failure test in a separate child process."""

    temporary_root = Path(
        tempfile.mkdtemp(
            prefix="layer_03_04_29_runtime_registry_"
        )
    )

    unrelated = subprocess.Popen(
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

    try:
        script_path = Path(__file__).resolve()

        result = subprocess.run(
            [
                sys.executable,
                str(script_path),
                "--intentional-runtime-failure",
                "--evidence-directory",
                str(temporary_root),
            ],
            text=True,
            capture_output=True,
            check=False,
        )

        combined_output = result.stdout + result.stderr

        print(combined_output, end="", flush=True)

        evidence_file = temporary_root / "owned_pids.json"

        records: list[dict[str, int | str]] = []

        if evidence_file.is_file():
            records = json.loads(
                evidence_file.read_text(
                    encoding="utf-8"
                )
            )

        checks: list[tuple[bool, str]] = [
            (
                result.returncode == 1,
                "intentional runtime failure returns exit code 1",
            ),
            (
                len(records) == 2,
                "two owned runtime groups were recorded",
            ),
            (
                "R5_INTENTIONAL_RUNTIME_GATE: FAIL"
                in combined_output,
                "intentional runtime gate failed",
            ),
            (
                "R5_INTENTIONAL_RUNTIME_GATE: PASS"
                not in combined_output,
                "failed runtime gate never printed PASS",
            ),
            (
                "R5_AFTER_FAILURE_SHOULD_NOT_PRINT"
                not in combined_output,
                "execution stopped after the failed gate",
            ),
            (
                process_is_active(unrelated.pid),
                "unrelated process survived owned cleanup",
            ),
        ]

        stop_b = combined_output.find(
            "STOPPING: runtime B:"
        )

        stop_a = combined_output.find(
            "STOPPING: runtime A:"
        )

        checks.append(
            (
                stop_b >= 0
                and stop_a >= 0
                and stop_b < stop_a,
                "cleanup stopped runtime B before runtime A",
            )
        )

        for record in records:
            leader_pid = int(record["leader_pid"])
            child_pid = int(record["child_pid"])
            name = str(record["name"])

            leader_stopped = wait_until_inactive(
                leader_pid,
                timeout_sec=3.0,
            )

            child_stopped = wait_until_inactive(
                child_pid,
                timeout_sec=3.0,
            )

            checks.append(
                (
                    leader_stopped,
                    f"{name} leader stopped",
                )
            )

            checks.append(
                (
                    child_stopped,
                    f"{name} child stopped",
                )
            )

        failed = False

        for passed, description in checks:
            if passed:
                print(
                    f"PASS: {description}",
                    flush=True,
                )
            else:
                print(
                    f"FAIL: {description}",
                    flush=True,
                )
                failed = True

        if failed:
            print(
                "REPAIR 03-04.29-R5 "
                "RUNTIME REGISTRY GATE: FAIL",
                flush=True,
            )
            return 1

        print(
            "REPAIR 03-04.29-R5 "
            "RUNTIME REGISTRY GATE: PASS",
            flush=True,
        )

        return 0

    finally:
        stop_single_process(unrelated)

        shutil.rmtree(
            temporary_root,
            ignore_errors=True,
        )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(
        description=(
            "Layer 03-04.29 owned runtime registry"
        )
    )

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--self-test",
        action="store_true",
        help=(
            "verify automatic reverse-order "
            "owned runtime cleanup"
        ),
    )

    mode.add_argument(
        "--intentional-runtime-failure",
        action="store_true",
        help=argparse.SUPPRESS,
    )

    parser.add_argument(
        "--evidence-directory",
        type=Path,
        help=argparse.SUPPRESS,
    )

    return parser.parse_args()


def main() -> int:
    """Program entry point."""

    arguments = parse_arguments()

    if arguments.self_test:
        return self_test()

    if arguments.intentional_runtime_failure:
        if arguments.evidence_directory is None:
            print(
                "FAIL: --evidence-directory is required",
                file=sys.stderr,
            )
            return 2

        return run_controlled(
            lambda harness: intentional_runtime_failure(
                harness,
                arguments.evidence_directory,
            )
        )

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
