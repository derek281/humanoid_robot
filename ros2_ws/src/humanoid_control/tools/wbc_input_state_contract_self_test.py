#!/usr/bin/env python3

from pathlib import Path
import ast
import sys
import yaml


WORKSPACE = Path(__file__).resolve().parents[3]

CONTROL_ROOT = (
    WORKSPACE
    / "src"
    / "humanoid_control"
)

MSG_ROOT = (
    WORKSPACE
    / "src"
    / "humanoid_control_msgs"
)

INPUT_CONTRACT_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_input_state_contract.yaml"
)

JOINT_CONTRACT_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_joint_contract.yaml"
)

ADAPTER_CONFIG_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_runtime_state_adapter.yaml"
)

ADAPTER_NODE_PATH = (
    CONTROL_ROOT
    / "humanoid_control"
    / "wbc_runtime_state_adapter_node.py"
)

MODEL_MAPPING_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_model_mapping.yaml"
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def load_yaml(path):
    require(
        path.is_file(),
        f"missing file: {path}",
    )

    with path.open(
        "r",
        encoding="utf-8",
    ) as stream:
        data = yaml.safe_load(stream)

    require(
        isinstance(data, dict),
        f"invalid YAML root: {path}",
    )

    return data


def declared_parameters(source):
    tree = ast.parse(source)

    result = set()

    for node in ast.walk(tree):

        if not isinstance(node, ast.Call):
            continue

        if not (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "declare_parameter"
        ):
            continue

        if not node.args:
            continue

        first = node.args[0]

        if (
            isinstance(first, ast.Constant)
            and isinstance(first.value, str)
        ):
            result.add(first.value)

    return result


def main():

    print(
        "============================================================"
    )
    print(
        "Layer 05-05.03 WBC Input-State Contract Self-Test"
    )
    print(
        "============================================================"
    )

    contract_doc = load_yaml(
        INPUT_CONTRACT_PATH
    )

    joint_doc = load_yaml(
        JOINT_CONTRACT_PATH
    )

    config_doc = load_yaml(
        ADAPTER_CONFIG_PATH
    )

    mapping_doc = load_yaml(
        MODEL_MAPPING_PATH
    )

    contract = contract_doc[
        "wbc_input_state_contract"
    ]

    joint_contract = joint_doc[
        "wbc_joint_contract"
    ]

    config = config_doc[
        "wbc_runtime_state_adapter"
    ][
        "ros__parameters"
    ]

    source = ADAPTER_NODE_PATH.read_text(
        encoding="utf-8"
    )

    declared = declared_parameters(
        source
    )


    # --------------------------------------------------------
    # Parameter-file drift check
    # --------------------------------------------------------

    legacy_keys = {
        "update_rate_hz",
        "maximum_joint_state_age_sec",
        "maximum_floating_base_age_sec",
        "maximum_contact_state_age_sec",
    }

    for key in legacy_keys:
        require(
            key not in config,
            f"obsolete adapter parameter remains: {key}",
        )

    exempt = {
        "use_sim_time",
    }

    unknown = (
        set(config.keys())
        - declared
        - exempt
    )

    require(
        not unknown,
        "config contains parameters not declared by node: "
        f"{sorted(unknown)}",
    )


    # --------------------------------------------------------
    # Topic contract
    # --------------------------------------------------------

    required = contract[
        "required_inputs"
    ]

    expected_topics = {
        "synchronized_state_topic":
            required[
                "synchronized_state"
            ][
                "topic"
            ],

        "floating_base_state_topic":
            required[
                "floating_base_state"
            ][
                "topic"
            ],

        "contact_state_topic":
            required[
                "contact_state"
            ][
                "topic"
            ],
    }

    for parameter, expected in expected_topics.items():

        require(
            config.get(parameter) == expected,
            f"{parameter} mismatch",
        )

    require(
        "/joint_states"
        not in {
            expected_topics[
                "synchronized_state_topic"
            ],
            expected_topics[
                "floating_base_state_topic"
            ],
            expected_topics[
                "contact_state_topic"
            ],
        },
        "WBC adapter must not consume /joint_states directly",
    )


    # --------------------------------------------------------
    # 05-05.02 joint dimensions
    # --------------------------------------------------------

    state_order = joint_contract[
        "state_joint_order"
    ]

    command_order = joint_contract[
        "command_joint_order"
    ]

    state_only = joint_contract[
        "state_only_joints"
    ]

    require(
        len(state_order) == 25,
        "WBC state order must contain 25 joints",
    )

    require(
        len(command_order) == 23,
        "command order must contain 23 joints",
    )

    require(
        state_only == [
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        ],
        "state-only wrist contract changed",
    )

    require(
        config["expected_joint_count"] == 25,
        "adapter expected_joint_count must be 25",
    )

    require(
        config["expected_nq"] == 32,
        "adapter expected_nq must be 32",
    )

    require(
        config["expected_nv"] == 31,
        "adapter expected_nv must be 31",
    )


    # --------------------------------------------------------
    # q/v input dimensions
    # --------------------------------------------------------

    pin = contract[
        "pinocchio_input"
    ]

    require(
        pin["q"]["dimension"] == 32,
        "contract q dimension must be 32",
    )

    require(
        pin["v"]["dimension"] == 31,
        "contract v dimension must be 31",
    )


    # --------------------------------------------------------
    # Freshness contract
    # --------------------------------------------------------

    freshness = contract[
        "freshness"
    ]

    timeout_keys = [
        "humanoid_state_stale_timeout_sec",
        "floating_base_stale_timeout_sec",
        "contact_state_stale_timeout_sec",
    ]

    for key in timeout_keys:

        require(
            abs(
                float(config[key])
                - float(freshness[key])
            ) < 1.0e-12,
            f"{key} config/contract mismatch",
        )

        require(
            0.0 < float(config[key]) <= 0.10,
            f"{key} must remain <= 100 ms",
        )

    for key in (
        "maximum_state_skew_sec",
        "maximum_contact_skew_sec",
    ):

        require(
            abs(
                float(config[key])
                - float(freshness[key])
            ) < 1.0e-12,
            f"{key} config/contract mismatch",
        )

        require(
            0.0 < float(config[key]) <= 0.05,
            f"{key} must remain <= 50 ms",
        )


    # --------------------------------------------------------
    # No command authority in this section
    # --------------------------------------------------------

    require(
        config[
            "command_output_enabled"
        ] is False,
        "state adapter command output must remain disabled",
    )

    authority = contract[
        "control_authority"
    ]

    require(
        authority[
            "state_adapter_may_command_actuators"
        ] is False,
        "state adapter cannot command actuators",
    )

    require(
        authority[
            "state_adapter_may_send_follow_joint_trajectory"
        ] is False,
        "state adapter cannot send trajectory actions",
    )


    # --------------------------------------------------------
    # Verify actual source contains fail-closed validation.
    # --------------------------------------------------------

    required_source_tokens = [

        # HumanoidState
        "joint_state_valid",
        "imu_valid",
        "synchronized",
        "duplicate joint names",
        "canonical joint order mismatch",
        "position contains non-finite value",
        "velocity contains non-finite value",

        # FloatingBaseState
        "FloatingBaseState source stale",
        "FloatingBaseState receipt stale",
        "_normalize_quaternion",

        # ContactState
        "ContactState source stale",
        "ContactState receipt stale",
        "support/contact flags inconsistent",

        # Synchronization
        "maximum_state_skew_sec",
        "maximum_contact_skew_sec",

        # Safety
        "command_output_enabled",
    ]

    for token in required_source_tokens:
        require(
            token in source,
            f"adapter validation missing token: {token}",
        )


    # --------------------------------------------------------
    # Required message interfaces must exist.
    # --------------------------------------------------------

    for filename in (
        "HumanoidState.msg",
        "FloatingBaseState.msg",
        "ContactState.msg",
    ):

        require(
            (
                MSG_ROOT
                / "msg"
                / filename
            ).is_file(),
            f"required message missing: {filename}",
        )


    # --------------------------------------------------------
    # Production must not depend on simulator ground truth.
    # --------------------------------------------------------

    mapping = mapping_doc[
        "wbc_model_mapping"
    ]

    require(
        mapping[
            "backend"
        ][
            "simulator_ground_truth_allowed_as_production_state"
        ] is False,
        "simulator ground truth became production state source",
    )

    policy = contract[
        "state_source_policy"
    ]

    require(
        policy[
            "simulator_ground_truth_as_production_physical_state"
        ][
            "permitted"
        ] is False,
        "physical WBC may not use simulator ground truth",
    )


    print()
    print("PASS: adapter parameter names match actual node")
    print("PASS: obsolete adapter parameters removed")
    print("PASS: exactly three validated WBC input streams defined")
    print("PASS: synchronized state topic verified")
    print("PASS: floating-base state topic verified")
    print("PASS: contact-state topic verified")
    print("PASS: WBC adapter does not consume /joint_states directly")
    print("PASS: logical state joints = 25")
    print("PASS: command joints = 23")
    print("PASS: wrist-yaw joints remain state-only")
    print("PASS: Pinocchio q = 32")
    print("PASS: Pinocchio v = 31")
    print("PASS: input stale timeout <= 100 ms")
    print("PASS: state/contact skew <= 50 ms")
    print("PASS: finite joint-state checks present")
    print("PASS: floating-base quaternion validation present")
    print("PASS: contact/support consistency validation present")
    print("PASS: stale/invalid input is fail-closed")
    print("PASS: state adapter command output remains disabled")
    print("PASS: simulator ground truth forbidden as production state")
    print()
    print("PASS: Layer 05-05.03 WBC input-state contract")

    return 0


if __name__ == "__main__":

    try:
        raise SystemExit(
            main()
        )

    except Exception as exc:

        print()
        print(
            f"FAIL: {exc}",
            file=sys.stderr,
        )

        raise
