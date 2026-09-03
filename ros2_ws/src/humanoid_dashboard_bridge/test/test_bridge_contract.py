from pathlib import Path
import xml.etree.ElementTree as ET


PACKAGE_ROOT=(
    Path(__file__)
    .resolve()
    .parents[1]
)


def test_package_xml():

    root=ET.parse(
        PACKAGE_ROOT
        / "package.xml"
    ).getroot()

    assert (
        root.find("name").text
        =="humanoid_dashboard_bridge"
    )


def test_console_script():

    text=(
        PACKAGE_ROOT
        .joinpath(
            "setup.py"
        )
        .read_text()
    )

    assert (
        "dashboard_bridge"
        in text
    )

    assert (
        "bridge_node:main"
        in text
    )


def test_wsl2_configuration():

    text=(
        PACKAGE_ROOT
        .joinpath(
            "config",
            "dashboard_bridge.yaml",
        )
        .read_text()
    )

    assert (
        "development_wsl2"
        in text
    )

    assert (
        "physical_output: false"
        in text
    )

    assert (
        "enable_physical_transport: false"
        in text
    )


def test_future_computer_roles():

    text=(
        PACKAGE_ROOT
        .joinpath(
            "config",
            "dashboard_bridge.yaml",
        )
        .read_text()
    )

    assert (
        "NANOPC_T6"
        in text
    )

    assert (
        "JETSON_ORIN_NX"
        in text
    )


def test_application_ros_io_stage_02_46():

    text=(
        PACKAGE_ROOT
        .joinpath(
            "config",
            "dashboard_bridge.yaml",
        )
        .read_text()
    )

    # Dashboard 02-44
    assert (
        "enable_topic_subscriptions: true"
        in text
    )

    # Dashboard 02-45
    assert (
        "enable_command_publishers: true"
        in text
    )

    # Dashboard 02-46
    assert (
        "enable_service_clients: true"
        in text
    )

    # Dashboard 02-47 is not implemented yet.
    assert (
        "enable_action_clients: false"
        in text
    )
