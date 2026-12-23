import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(scope="session")
def shared_client():
    with TestClient(app) as client:
        yield client

@pytest.fixture(scope="session")
def mcp_client(shared_client):
    return shared_client

@pytest.fixture(scope="session")
def agent_client(shared_client):
    return shared_client
