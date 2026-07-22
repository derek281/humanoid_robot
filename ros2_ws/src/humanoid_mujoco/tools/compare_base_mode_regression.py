#!/usr/bin/env python3

"""Compare ASIMOV floating and fixed runtime signatures."""

from __future__ import annotations

import json
from pathlib import Path


LOG_ROOT = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/logs/component_00_06/base_mode_regression"
)

OFFLINE_REPORT = (
    LOG_ROOT
    / "offline_fixed_floating_report.json"
)

FLOATING_REPORT = (
    LOG_ROOT
    / "floating_runtime_signature.json"
)

FIXED_REPORT = (
    LOG_ROOT
    / "fixed_runtime_signature.json"
)

FINAL_REPORT = (
    LOG_ROOT
    / "fixed_floating_final_report.json"
)


def read_json(
    path: Path,
) -> dict:
    """Read one required JSON report."""

    if not path.is_file():
        raise FileNotFoundError(
            f"Required report is missing: {path}"
        )

    return json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )


try:
    offline = read_json(
        OFFLINE_REPORT
    )

    floating = read_json(
        FLOATING_REPORT
    )

    fixed = read_json(
        FIXED_REPORT
    )

except Exception as error:
    print(
        "FAIL:",
        type(error).__name__,
        error,
    )

else:
    checks = {
        "offline_report_passed": (
            offline.get("status")
            == "passed"
        ),
        "floating_runtime_passed": (
            floating.get("status")
            == "passed"
        ),
        "fixed_runtime_passed": (
            fixed.get("status")
            == "passed"
        ),
        "joint_names_identical": (
            floating.get("joint_names")
            == fixed.get("joint_names")
        ),
        "controlled_joint_count_23": (
            len(
                floating.get(
                    "joint_names",
                    [],
                )
            )
            == 23
        ),
        "controller_states_identical": (
            floating.get(
                "controller_states"
            )
            == fixed.get(
                "controller_states"
            )
        ),
        "required_topics_identical": (
            floating.get(
                "required_topics"
            )
            == fixed.get(
                "required_topics"
            )
        ),
        "floating_effort_unclaimed_23": (
            floating.get(
                "unclaimed_effort_count"
            )
            == 23
        ),
        "fixed_effort_unclaimed_23": (
            fixed.get(
                "unclaimed_effort_count"
            )
            == 23
        ),
        "fixed_translation_bounded": (
            fixed.get(
                "maximum_base_translation_m",
                float("inf"),
            )
            <= 0.01
        ),
        "fixed_rotation_bounded": (
            fixed.get(
                "maximum_base_rotation_rad",
                float("inf"),
            )
            <= 0.02
        ),
    }

    passed = all(
        checks.values()
    )

    report = {
        "section": "00-06.19",
        "status": (
            "passed"
            if passed
            else "failed"
        ),
        "checks": checks,
        "floating_summary": {
            "base_translation_m": (
                floating.get(
                    "maximum_base_translation_m"
                )
            ),
            "base_rotation_rad": (
                floating.get(
                    "maximum_base_rotation_rad"
                )
            ),
        },
        "fixed_summary": {
            "base_translation_m": (
                fixed.get(
                    "maximum_base_translation_m"
                )
            ),
            "base_rotation_rad": (
                fixed.get(
                    "maximum_base_rotation_rad"
                )
            ),
        },
    }

    FINAL_REPORT.write_text(
        json.dumps(
            report,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("=" * 78)
    print("SECTION 00-06.19 FINAL BASE-MODE REGRESSION")
    print("=" * 78)

    for name, result in checks.items():
        print(
            f"{name:42s}: "
            f"{'PASS' if result else 'FAIL'}"
        )

    print()
    print("Report:", FINAL_REPORT)

    if passed:
        print()
        print(
            "RESULT: Section 00-06.19 base-mode regression PASSED."
        )
    else:
        print()
        print(
            "RESULT: Section 00-06.19 base-mode regression FAILED."
        )
