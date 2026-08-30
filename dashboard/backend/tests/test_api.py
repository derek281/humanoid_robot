from fastapi.testclient import TestClient
from app.main import app

client=TestClient(app)
def test_health(): assert client.get('/api/health').json()['ok'] is True
def test_telemetry_has_joints(): assert len(client.get('/api/telemetry').json()['joints']) >= 12
