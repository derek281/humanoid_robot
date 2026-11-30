#!/usr/bin/env python3

from pathlib import Path
import os

import onnx


ROOT = (
    Path.home()
    / "robot_project"
    / "offline_packages"
    / "models"
    / "face_recognition"
)

SOURCE_ROOT = (
    ROOT
    / "buffalo_l"
)

PRODUCTION_ROOT = (
    ROOT
    / "production"
)


def shape(value_info):

    result = []

    for dim in (
        value_info
        .type
        .tensor_type
        .shape
        .dim
    ):

        if dim.dim_value:
            result.append(
                int(dim.dim_value)
            )

        elif dim.dim_param:
            result.append(
                str(dim.dim_param)
            )

        else:
            result.append(
                None
            )

    return result


def is_recognition_model(
    model,
):

    for output in model.graph.output:

        dims = shape(
            output
        )

        if (
            len(dims) == 2
            and dims[-1] == 512
        ):

            return True

    return False


def is_detector(
    model,
):

    inputs = [
        shape(x)
        for x in model.graph.input
    ]

    image_input = any(
        len(x) == 4
        and x[1] == 3
        for x in inputs
    )

    return (
        image_input
        and
        len(
            model.graph.output
        ) >= 6
    )


def replace_link(
    destination,
    source,
):

    if (
        destination.exists()
        or destination.is_symlink()
    ):

        destination.unlink()

    relative = os.path.relpath(
        source,
        destination.parent,
    )

    destination.symlink_to(
        relative
    )


def main():

    PRODUCTION_ROOT.mkdir(
        parents=True,
        exist_ok=True,
    )

    detectors = []

    recognizers = []

    for path in sorted(
        SOURCE_ROOT.rglob("*.onnx")
    ):

        model = onnx.load(
            str(path),
            load_external_data=False,
        )

        if is_recognition_model(
            model
        ):

            recognizers.append(
                path
            )

        elif is_detector(
            model
        ):

            detectors.append(
                path
            )

    if len(detectors) != 1:

        print(
            "FAIL: detector candidate count =",
            len(detectors),
        )

        raise SystemExit(1)

    if len(recognizers) != 1:

        print(
            "FAIL: recognition candidate count =",
            len(recognizers),
        )

        raise SystemExit(2)

    detector = detectors[0]
    recognizer = recognizers[0]

    replace_link(
        PRODUCTION_ROOT
        / "scrfd.onnx",
        detector,
    )

    replace_link(
        PRODUCTION_ROOT
        / "arcface.onnx",
        recognizer,
    )

    print()
    print("SCRFD:")
    print(detector)

    print()
    print("ArcFace recognition:")
    print(recognizer)

    print()
    print("Production links created:")
    print(
        PRODUCTION_ROOT
        / "scrfd.onnx"
    )
    print(
        PRODUCTION_ROOT
        / "arcface.onnx"
    )

    print()
    print("RESULT: PASS")


if __name__ == "__main__":
    main()
