from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.constants import messages
from app.controllers.controller import router
from app.database import get_db
from app.exceptions.handlers import register_handlers

@pytest.fixture
def api():
    db = Mock(spec=Session)

    def assign_id(task):
        task.id = 1

    db.add.side_effect = assign_id
    app = FastAPI()
    app.include_router(router)
    register_handlers(app)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        yield client, db

def test_successful_csv_response(api):
    client, db = api
    response = client.post("/tasks", data={"column": "value"},
                           files={"file": ("data.csv", "value\n1\n3\n", "text/csv")})
    assert response.status_code == 201
    assert response.json() == {
        "id": 1, "column": "value", "status": "completed",
        "result": {"count": 2, "min": 1.0, "max": 3.0, "mean": 2.0}, "error": None,
    }
    db.rollback.assert_not_called()

@pytest.mark.parametrize("value", ["NaN", "inf", "+inf", "-inf"])
def test_non_finite_csv_marks_task_failed(api, value):
    client, db = api
    response = client.post("/tasks", data={"column": "value"},
                           files={"file": ("data.csv", f"value\n{value}\n", "text/csv")})
    assert response.status_code == 201
    assert response.json() == {
        "id": 1, "column": "value", "status": "failed", "result": None,
        "error": messages.NON_FINITE_VALUE.format(value=value, column="value"),
    }
    assert db.commit.call_count == 3
    db.rollback.assert_not_called()

@pytest.mark.parametrize(("operation", "failure_at"), [
    ("commit", 1), ("commit", 2), ("commit", 3),
    ("refresh", 1), ("refresh", 2), ("refresh", 3),
])
def test_write_error_rolls_back_and_returns_503(api, operation, failure_at, caplog):
    client, db = api
    error = OperationalError("statement", {}, Exception("private connection details"))
    getattr(db, operation).side_effect = [None] * (failure_at - 1) + [error]
    response = client.post("/tasks", data={"column": "value"},
                           files={"file": ("data.csv", "value\n2\n", "text/csv")})
    assert response.status_code == 503
    assert response.json() == {"error": messages.DATABASE_ERROR}
    db.rollback.assert_called_once_with()
    assert db.commit.call_count == failure_at
    assert any(record.exc_info and record.exc_info[1] is error for record in caplog.records)

@pytest.mark.parametrize("path", ["/tasks", "/tasks/1"])
def test_read_error_returns_503(api, path):
    client, db = api
    error = OperationalError("statement", {}, Exception("private connection details"))
    db.get.side_effect = error
    db.query.return_value.order_by.return_value.all.side_effect = error
    response = client.get(path)
    assert response.status_code == 503
    assert response.json() == {"error": messages.DATABASE_ERROR}
    db.rollback.assert_called_once_with()

def test_integrity_error_rolls_back_and_returns_500(api):
    client, db = api
    db.commit.side_effect = IntegrityError("statement", {}, Exception("private constraint details"))
    response = client.post("/tasks", data={"column": "value"},
                           files={"file": ("data.csv", "value\n2\n", "text/csv")})
    assert response.status_code == 500
    assert response.json() == {"error": messages.DATABASE_ERROR}
    db.rollback.assert_called_once_with()