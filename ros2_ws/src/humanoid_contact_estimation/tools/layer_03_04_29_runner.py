#!/usr/bin/env python3

"""
Layer 03-04.29 controlled runtime runner.

This module provides fail-fast gates and guaranteed cleanup for the
contact-estimation runtime tests.

Important behavior:
- A failed gate immediately stops the current child process.
- Code after a failed gate cannot execute.
- Registered cleanup callbacks execute in reverse order.
- The parent terminal remains open.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence


class GateFailure(RuntimeError):
    """Raised when a mandatory validation gate fails."""


CleanupCallback = Callable[[], None]


@dataclass
class RuntimeHarness:
    """Fail-fast gate and cleanup controller."""

    cleanup_callbacks: list[tuple[str, CleanupCallback]] = field(
        default_factory=list
    )
    cleanup_started: bool = False

    def register_cleanup(
        self,
        name: str,
        callback: CleanupCallback,
    ) -> None:
        """Register one cleanup operation."""

        self.cleanup_callbacks.append((name, callback))

    def gate(
        self,
        name: str,
        passed: bool,
        detail: str = "",
    ) -> None:
        """Pass one gate or stop execution immediately."""

        if passed:
            print(f"{name}: PASS", flush=True)
            return

        print(f"{name}: FAIL", flush=True)

        if detail:
            print(f"FAIL: {detail}", flush=True)

        raise GateFailure(detail or name)

    def require_file(
        self,
        name: str,
        path: Path,
    ) -> None:
        """Require one file to exist."""

        self.gate(
            name,
            path.is_file(),
            f"required file does not exist: {path}",
        )

    def require_equal(
        self,
        name: str,
        actual: object,
        expected: object,
    ) -> None:
        """Require two values to be equal."""

        self.gate(
            name,
            actual == expected,
            f"expected {expected!r}, received {actual!r}",
        )

    def command_gate(
        self,
        name: str,
        command: Sequence[str],
        *,
        timeout_sec: float = 30.0,
        cwd: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """
        Execute one external command.

        Standard output and standard error are preserved in the evidence
        output. Any timeout or nonzero return code fails the gate.
        """

        printable = " ".join(str(item) for item in command)
        print(f"COMMAND: {printable}", flush=True)

        try:
            result = subprocess.run(
                [str(item) for item in command],
                cwd=str(cwd) if cwd is not None else None,
                text=True,
                capture_output=True,
                timeout=timeout_sec,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""

            if stdout:
                print(stdout, end="", flush=True)

            if stderr:
                print(stderr, end="", file=sys.stderr, flush=True)

            self.gate(
                name,
                False,
                f"command exceeded {timeout_sec:.1f} seconds",
            )

            raise AssertionError("unreachable")

        if result.stdout:
            print(result.stdout, end="", flush=True)

        if result.stderr:
            print(
                result.stderr,
                end="",
                file=sys.stderr,
                flush=True,
            )

        self.gate(
            name,
            result.returncode == 0,
            f"command returned exit code {result.returncode}",
        )

        return result

    def cleanup(self) -> None:
        """Run every registered cleanup operation once."""

        if self.cleanup_started:
            return

        self.cleanup_started = True

        for name, callback in reversed(self.cleanup_callbacks):
            try:
                print(f"CLEANUP: {name}", flush=True)
                callback()
            except Exception as exc:  # noqa: BLE001
                print(
                    f"WARNING: cleanup '{name}' failed: {exc}",
                    file=sys.stderr,
                    flush=True,
                )


def run_controlled(
    operation: Callable[[RuntimeHarness], None],
) -> int:
    """Run one operation with fail-fast handling and cleanup."""

    harness = RuntimeHarness()

    try:
        operation(harness)
        return 0

    except GateFailure:
        return 1

    except KeyboardInterrupt:
        print("STOPPED: keyboard interrupt", flush=True)
        return 130

    except Exception as exc:  # noqa: BLE001
        print(
            f"UNHANDLED_ERROR: {type(exc).__name__}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        return 2

    finally:
        harness.cleanup()


def intentional_failure_operation(
    harness: RuntimeHarness,
) -> None:
    """
    Deliberately fail one gate.

    The marker after the failed gate must never be printed.
    """

    harness.register_cleanup(
        "self-test cleanup",
        lambda: print(
            "SELF_TEST_CLEANUP_EXECUTED",
            flush=True,
        ),
    )

    harness.gate(
        "SELF_TEST_INITIAL_GATE",
        True,
    )

    harness.gate(
        "SELF_TEST_INTENTIONAL_GATE",
        False,
        "intentional failure used to verify fail-fast behavior",
    )

    # This line must be unreachable.
    print(
        "SELF_TEST_AFTER_FAILURE_SHOULD_NOT_PRINT",
        flush=True,
    )


def run_self_test() -> int:
    """Validate fail-fast and cleanup behavior in a child process."""

    script_path = Path(__file__).resolve()

    result = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--intentional-failure",
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    combined_output = result.stdout + result.stderr

    print(combined_output, end="", flush=True)

    checks = [
        (
            result.returncode == 1,
            "intentional failure returns exit code 1",
        ),
        (
            "SELF_TEST_INITIAL_GATE: PASS"
            in combined_output,
            "initial passing gate is recorded",
        ),
        (
            "SELF_TEST_INTENTIONAL_GATE: FAIL"
            in combined_output,
            "failed gate is recorded",
        ),
        (
            "SELF_TEST_INTENTIONAL_GATE: PASS"
            not in combined_output,
            "failed gate never prints PASS",
        ),
        (
            "SELF_TEST_AFTER_FAILURE_SHOULD_NOT_PRINT"
            not in combined_output,
            "execution stops immediately after failure",
        ),
        (
            "SELF_TEST_CLEANUP_EXECUTED"
            in combined_output,
            "cleanup executes after failure",
        ),
    ]

    failed = False

    for passed, description in checks:
        if passed:
            print(f"PASS: {description}", flush=True)
        else:
            print(f"FAIL: {description}", flush=True)
            failed = True

    if failed:
        print(
            "REPAIR 03-04.29-R3 FAIL-FAST GATE: FAIL",
            flush=True,
        )
        return 1

    print(
        "REPAIR 03-04.29-R3 FAIL-FAST GATE: PASS",
        flush=True,
    )
    return 0


def parse_arguments() -> argparse.Namespace:
    """Parse runner command-line arguments."""

    parser = argparse.ArgumentParser(
        description=(
            "Controlled Layer 03-04.29 runtime runner"
        )
    )

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--self-test",
        action="store_true",
        help="validate fail-fast and cleanup behavior",
    )

    mode.add_argument(
        "--intentional-failure",
        action="store_true",
        help=argparse.SUPPRESS,
    )

    return parser.parse_args()


def main() -> int:
    """Program entry point."""

    arguments = parse_arguments()

    if arguments.self_test:
        return run_self_test()

    if arguments.intentional_failure:
        return run_controlled(
            intentional_failure_operation
        )

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
