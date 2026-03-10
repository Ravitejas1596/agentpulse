"""
Tests for FastAPI endpoints using TestClient.
"""
import sys, os, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ["AGENTPULSE_DB_PATH"] = os.path.join(tempfile.gettempdir(), "agentpulse_api_test.db")

import pytest
from fastapi.testclient import TestClient

from api.main import app
from db.database import reset_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_db():
    reset_db()
    yield


def test_root():
    r = client.get("/")
    assert r.status_code == 200
    data = r.json()
    assert data["app"] == "AgentPulse"


def test_latest_issue_empty():
    r = client.get("/latest-issue")
    assert r.status_code == 404


def test_issues_empty():
    r = client.get("/issues")
    assert r.status_code == 200
    assert r.json()["total"] == 0


def test_subscribe():
    r = client.post("/subscribe", json={"email": "test@example.com"})
    assert r.status_code == 200
    assert "Subscribed" in r.json()["message"]


def test_subscribe_duplicate():
    client.post("/subscribe", json={"email": "dup@example.com"})
    r = client.post("/subscribe", json={"email": "dup@example.com"})
    assert r.status_code == 200
    assert "Already" in r.json()["message"]


def test_get_user_profile_default():
    r = client.get("/user-profile?user_id=default")
    assert r.status_code == 200


def test_set_user_interests():
    r = client.post("/user-interests", json={
        "topics": [
            {"topic": "AI Agents", "interest_weight": 1.5},
            {"topic": "LLM", "interest_weight": 1.2},
        ],
        "user_id": "default"
    })
    assert r.status_code == 200
    assert len(r.json()["topics"]) == 2


def test_quiz_answer_invalid_quality():
    r = client.post("/quiz-answer", json={"quiz_id": "abc", "quality": 10, "user_id": "default"})
    assert r.status_code == 400


def test_quiz_empty():
    r = client.get("/quiz?user_id=default")
    assert r.status_code == 200
    assert r.json()["count"] == 0
