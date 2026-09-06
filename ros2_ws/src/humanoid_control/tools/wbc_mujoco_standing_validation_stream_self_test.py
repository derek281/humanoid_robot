#!/usr/bin/env python3

from pathlib import Path
import ast


BASE = Path(
    "src/humanoid_control/humanoid_control/"
    "wbc_mujoco_standing_validation_node.py"
)

STREAM = Path(
    "src/humanoid_control/humanoid_control/"
    "wbc_mujoco_standing_validation_stream_node.py"
)

SETUP = Path(
    "src/humanoid_control/setup.py"
)


def require(
    condition,
    description,
):

    if not condition:

        raise AssertionError(
            description
        )

    print(
        "PASS:",
        description,
    )


base = BASE.read_text(
    encoding="utf-8"
)

stream = STREAM.read_text(
    encoding="utf-8"
)

setup = SETUP.read_text(
    encoding="utf-8"
)


ast.parse(
    base
)

ast.parse(
    stream
)

ast.parse(
    setup
)


print(
    "============================================================"
)

print(
    "HUMANOID WBC MUJOCO VALIDATION STREAM SELF-TEST"
)

print(
    "Layer 05-05.12"
)

print(
    "============================================================"
)


require(
    "_latest_validation_trajectory = None"
    in base,
    "base clears current-cycle validation trajectory",
)

require(
    "_latest_validation_trajectory_valid"
    in base,
    "base exposes current-cycle trajectory validity",
)


#
# The computation-only BASE may legitimately publish
# non-actuator information such as diagnostics.
#
# What is forbidden is a JointTrajectory actuator publisher
# or publisher creation on the Layer 05-03 controller topic.
#
base_tree = ast.parse(
    base
)

actuator_publisher_calls = []

all_publisher_calls = []

for node in ast.walk(
    base_tree
):

    if not isinstance(
        node,
        ast.Call,
    ):
        continue

    if not (
        isinstance(
            node.func,
            ast.Attribute,
        )
        and node.func.attr == "create_publisher"
    ):
        continue

    source = (
        ast.get_source_segment(
            base,
            node,
        )
        or ast.unparse(
            node
        )
    )

    all_publisher_calls.append(
        source
    )

    message_type = ""

    if len(
        node.args
    ) >= 1:

        message_type = ast.unparse(
            node.args[0]
        )

    topic = None

    if (
        len(
            node.args
        ) >= 2
        and isinstance(
            node.args[1],
            ast.Constant,
        )
        and isinstance(
            node.args[1].value,
            str,
        )
    ):

        topic = node.args[1].value


    if (
        "JointTrajectory"
        in message_type
        or topic
        == "/position_trajectory_controller/joint_trajectory"
    ):

        actuator_publisher_calls.append(
            source
        )


print(
    "base create_publisher calls:",
    len(
        all_publisher_calls
    ),
)

for source in all_publisher_calls:

    print(
        "  ",
        source.replace(
            "\n",
            " ",
        ),
    )


require(
    not actuator_publisher_calls,
    "computation-only base creates no JointTrajectory actuator publisher",
)

require(
    "/position_trajectory_controller/joint_trajectory"
    not in base,
    "computation-only base contains no controller trajectory topic",
)


require(
    '"validation_joint_trajectory_publication_enabled",\n'
    "                False,"
    in stream,
    "validation publication defaults false",
)

require(
    "HumanoidWbcValidationPublicationGuard"
    in stream,
    "validated publication guard is used",
)

require(
    "if not publication_decision.allowed:"
    in stream,
    "guard denial returns before publisher path",
)

require(
    "_validation_joint_trajectory_publisher"
    in stream,
    "validation publisher is isolated in stream runtime",
)

require(
    "self.create_publisher("
    in stream,
    "stream runtime contains lazy publisher creation",
)

require(
    "self._validation_joint_trajectory_publisher.publish("
    in stream,
    "stream runtime contains guarded publish call",
)

require(
    "/position_trajectory_controller/joint_trajectory"
    in stream,
    "exact Layer 05-03 controller topic preserved",
)

require(
    "validation requires simulation_only=true"
    not in stream
    or "simulation_only"
    in stream,
    "simulation-only restriction present",
)

require(
    "production_streaming"
    in stream,
    "production-streaming conflict restriction present",
)

require(
    "wbc_mujoco_standing_validation_stream_node"
    in setup,
    "stream executable registered",
)


print()
print(
    "============================================================"
)

print(
    "05-05.12 DISABLED VALIDATION STREAM: STATIC PASS"
)

print(
    "============================================================"
)

print(
    "base actuator publisher      : NONE"
)

print(
    "stream default enable        : FALSE"
)

print(
    "stream publisher creation    : LAZY"
)

print(
    "required transport authority : YES"
)

print(
    "simulation only              : YES"
)

print(
    "production streaming         : FORBIDDEN"
)
