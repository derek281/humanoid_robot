"""
Dashboard control of unified perception functions.

No new ROS node is implemented here.

The existing ROS 2 parameter interface of:

    /perception_fusion_node

is used to set:

    active_functions

This works across DDS when the fusion node later runs on Jetson.
"""

from __future__ import annotations

import json
import subprocess

from pydantic import BaseModel


FUSION_NODE = (
    "/perception_fusion_node"
)

PARAMETER = (
    "active_functions"
)


SUPPORTED_FUNCTIONS = (
    "object_detection",
    "segmentation",
    "face_recognition",
    "facial_expression",
    "action_recognition",
    "ocr",
    "apriltag",
)


class PerceptionFunctionsRequest(
    BaseModel
):
    functions: list[str]


def _validate(
    functions: list[str],
):

    normalized = []

    for function in functions:

        name = (
            str(function)
            .strip()
            .lower()
        )


        if (
            name
            not in SUPPORTED_FUNCTIONS
        ):

            continue


        if name not in normalized:

            normalized.append(
                name
            )


    #
    # Keep at least one function selected.
    #
    # This avoids an ambiguous empty ROS string-array parameter.
    #
    if not normalized:

        normalized = [
            "object_detection"
        ]


    return normalized


def _run_ros2(
    args: list[str],
):

    try:

        result = subprocess.run(
            [
                "ros2",
                *args,
            ],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )


        return {
            "returncode":
                result.returncode,

            "stdout":
                result.stdout.strip(),

            "stderr":
                result.stderr.strip(),
        }


    except Exception as exc:

        return {
            "returncode":
                -1,

            "stdout":
                "",

            "stderr":
                (
                    type(exc).__name__
                    +
                    ": "
                    +
                    str(exc)
                ),
        }


def get_perception_functions():

    result = _run_ros2(
        [
            "param",
            "get",
            FUSION_NODE,
            PARAMETER,
        ]
    )


    active = []


    if result[
        "returncode"
    ] == 0:

        output = result[
            "stdout"
        ]


        #
        # ros2 param get normally returns:
        #
        #   String values are: ['object_detection', 'ocr']
        #
        for function in SUPPORTED_FUNCTIONS:

            if function in output:

                active.append(
                    function
                )


    if not active:

        active = [
            "object_detection"
        ]


    return {
        "ok":
            result[
                "returncode"
            ] == 0,

        "node":
            FUSION_NODE,

        "parameter":
            PARAMETER,

        "active_functions":
            active,

        "supported_functions":
            list(
                SUPPORTED_FUNCTIONS
            ),

        "ros":
            result,
    }


def set_perception_functions(
    request: PerceptionFunctionsRequest,
):

    functions = _validate(
        request.functions
    )


    #
    # JSON array is also valid YAML flow syntax,
    # which ROS 2 parameter CLI accepts for string arrays.
    #
    value = json.dumps(
        functions
    )


    result = _run_ros2(
        [
            "param",
            "set",
            FUSION_NODE,
            PARAMETER,
            value,
        ]
    )


    return {
        "ok":
            result[
                "returncode"
            ] == 0,

        "node":
            FUSION_NODE,

        "parameter":
            PARAMETER,

        "active_functions":
            functions,

        "supported_functions":
            list(
                SUPPORTED_FUNCTIONS
            ),

        "ros":
            result,
    }
