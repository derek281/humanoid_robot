from fastapi.testclient import TestClient

from app.main import app

from app.ops_store import (
    DATABASE_PATH,
)


client = TestClient(
    app
)


def test_fault_summary():

    response = client.get(
        "/api/faults/summary"
    )


    assert response.status_code == 200


    data = response.json()


    assert data[
        "ok"
    ] is True

    assert data[
        "simulation_only"
    ] is True

    assert data[
        "physical_output"
    ] is False

    assert data[
        "physical_transport"
    ] is False


def test_command_history():

    response = client.get(
        "/api/commands/history"
    )


    assert response.status_code == 200


    data = response.json()


    assert isinstance(
        data[
            "events"
        ],
        list,
    )


def test_runtime_config_safety():

    response = client.get(
        "/api/config"
    )


    assert response.status_code == 200


    config = response.json()[
        "config"
    ]


    assert config[
        "simulation_only"
    ] is True

    assert config[
        "physical_output"
    ] is False

    assert config[
        "physical_transport"
    ] is False


def test_runtime_config_rejects_physical_output():

    response = client.post(
        "/api/config",
        json={
            "physical_output":
                True,
        },
    )


    assert response.status_code == 400


    data = response.json()


    assert data[
        "ok"
    ] is False


def test_simulation_fault_injection():

    code = (
        "SIM_PYTEST_0278"
    )


    client.post(
        f"/api/simulation/faults/{code}/clear"
    )


    response = client.post(
        "/api/simulation/faults/inject",
        json={
            "code":
                code,

            "severity":
                "WARN",

            "summary":
                "pytest simulation fault",

            "detail":
                "Dashboard 02-78",
        },
    )


    assert response.status_code == 200


    summary = client.get(
        "/api/faults/summary"
    ).json()


    assert any(
        fault.get(
            "code"
        )
        ==
        code
        for fault in summary[
            "active"
        ]
    )


    response = client.post(
        f"/api/simulation/faults/{code}/clear"
    )


    assert response.status_code == 200


def test_websocket_heartbeat():

    with client.websocket_connect(
        "/ws/health"
    ) as websocket:

        first = websocket.receive_json()

        second = websocket.receive_json()


    assert first[
        "type"
    ] == "heartbeat"


    assert second[
        "sequence"
    ] > first[
        "sequence"
    ]


    assert second[
        "backend_online"
    ] is True


    assert second[
        "physical_output"
    ] is False


    assert second[
        "physical_transport"
    ] is False


def test_database_exists():

    assert DATABASE_PATH.exists()
