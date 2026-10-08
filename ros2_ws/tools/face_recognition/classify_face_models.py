#!/usr/bin/env python3

from pathlib import Path

import onnx


MODEL_ROOT = (
    Path.home()
    / "robot_project"
    / "offline_packages"
    / "models"
    / "face_recognition"
    / "buffalo_l"
)


def dimensions(value_info):

    dims = []

    tensor = (
        value_info.type.tensor_type
    )

    for dim in tensor.shape.dim:

        if dim.dim_value:

            dims.append(
                int(dim.dim_value)
            )

        elif dim.dim_param:

            dims.append(
                str(dim.dim_param)
            )

        else:

            dims.append(None)

    return dims


def classify(path):

    model = onnx.load(
        str(path),
        load_external_data=False,
    )

    inputs = [
        dimensions(x)
        for x in model.graph.input
    ]

    outputs = [
        dimensions(x)
        for x in model.graph.output
    ]

    role = "UNKNOWN"

    # ----------------------------------------------------------
    # Recognition / ArcFace-like model
    # ----------------------------------------------------------

    for output in outputs:

        if (
            len(output) == 2
            and output[-1] == 512
        ):

            role = "FACE_RECOGNITION_512D"
            break

    # ----------------------------------------------------------
    # SCRFD detector heuristic
    # ----------------------------------------------------------

    if role == "UNKNOWN":

        input_is_image = any(
            len(shape) == 4
            and len(shape) >= 2
            and shape[1] == 3
            for shape in inputs
        )

        if (
            input_is_image
            and len(outputs) >= 6
        ):

            role = "FACE_DETECTOR_SCRFD_CANDIDATE"

    # ----------------------------------------------------------
    # Auxiliary models
    # ----------------------------------------------------------

    if role == "UNKNOWN":

        flat_output_dims = []

        for shape in outputs:

            for dim in shape:

                if isinstance(
                    dim,
                    int,
                ):

                    flat_output_dims.append(
                        dim
                    )

        if 212 in flat_output_dims:

            role = "LANDMARK_2D_CANDIDATE"

        elif 3 in flat_output_dims:

            role = "ATTRIBUTE_CANDIDATE"

        else:

            role = "AUXILIARY_OR_UNKNOWN"

    return (
        role,
        inputs,
        outputs,
    )


def main():

    print()
    print("=" * 78)
    print(" HUMANOID ROBOT — FACE MODEL CLASSIFICATION")
    print("=" * 78)

    models = sorted(
        MODEL_ROOT.rglob("*.onnx")
    )

    if not models:

        print("FAIL: no ONNX models")
        raise SystemExit(1)

    recognizers = []

    detectors = []

    for path in models:

        role, inputs, outputs = (
            classify(path)
        )

        print()
        print("FILE :", path.name)
        print("ROLE :", role)
        print("INPUT:", inputs)
        print("OUTPUT:", outputs)

        if role == "FACE_RECOGNITION_512D":

            recognizers.append(
                path
            )

        if role == "FACE_DETECTOR_SCRFD_CANDIDATE":

            detectors.append(
                path
            )

    print()
    print("=" * 78)

    print(
        "Recognition candidates:",
        len(recognizers),
    )

    for path in recognizers:
        print("  ", path.name)

    print(
        "Detector candidates:",
        len(detectors),
    )

    for path in detectors:
        print("  ", path.name)

    print("=" * 78)

    if (
        len(recognizers) != 1
        or len(detectors) != 1
    ):

        print(
            "RESULT: REVIEW REQUIRED"
        )

        raise SystemExit(2)

    print("RESULT: PASS")


if __name__ == "__main__":
    main()
