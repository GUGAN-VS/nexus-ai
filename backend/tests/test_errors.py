"""The error format (app/core/errors.py, docs/API.md): every kind of error returns the same JSON shape."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, field_validator

from app.core.errors import AppError, ConflictError, NotFoundError, error_responses
from app.main import create_app


class ExampleForm(BaseModel):
    email: str
    password: str = Field(min_length=8)
    name: str

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter a name.")
        return value


class TooManyAttemptsError(AppError):
    status_code = 429
    code = "too_many_attempts"


def build_app() -> FastAPI:
    """The real app, with its error handlers, plus routes that fail on purpose."""
    app = create_app()

    @app.get("/api/test/missing-document")
    def missing_document():
        raise NotFoundError("This document doesn't exist, or it isn't shared with you.", code="document_not_found")

    @app.get("/api/test/conflict")
    def conflict():
        raise ConflictError()

    @app.get("/api/test/locked")
    def locked():
        raise TooManyAttemptsError("Too many attempts. Try again in 15 minutes.", headers={"Retry-After": "900"})

    @app.post("/api/test/form", responses=error_responses(422))
    def form(data: ExampleForm):
        return {"ok": True}

    @app.get("/api/test/crash")
    def crash():
        raise RuntimeError("database password is hunter2")

    return app


# raise_server_exceptions=False: return the 500 response a real client would get,
# instead of re-raising the crash inside the test
client = TestClient(build_app(), raise_server_exceptions=False)


def test_app_error_returns_its_status_code_code_and_message():
    response = client.get("/api/test/missing-document")

    assert response.status_code == 404
    # No "errors" key: it only appears on validation errors
    assert response.json() == {
        "code": "document_not_found",
        "detail": "This document doesn't exist, or it isn't shared with you.",
    }


def test_app_error_has_a_default_message():
    response = client.get("/api/test/conflict")

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"
    assert response.json()["detail"]


def test_app_error_can_send_headers():
    response = client.get("/api/test/locked")

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "900"
    assert response.json()["code"] == "too_many_attempts"


def test_unknown_address_returns_not_found():
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "detail": "There's nothing at this address."}


def test_wrong_method_returns_method_not_allowed():
    response = client.delete("/api/health")

    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"


def test_validation_error_lists_each_field_and_never_echoes_the_input():
    response = client.post("/api/test/form", json={"password": "secret1", "name": "   "})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    messages = {error["field"]: error["message"] for error in body["errors"]}
    assert set(messages) == {"email", "password", "name"}
    assert messages["name"] == "Enter a name."  # our own message, without Pydantic's "Value error, " prefix
    assert "secret1" not in response.text  # the submitted password is never sent back


def test_invalid_json_is_a_validation_error():
    response = client.post("/api/test/form", content="{not json", headers={"Content-Type": "application/json"})

    assert response.status_code == 422
    assert response.json()["errors"] == [{"field": "body", "message": "The request body isn't valid JSON."}]


def test_unexpected_error_hides_the_details():
    response = client.get("/api/test/crash")

    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert "hunter2" not in response.text


def test_api_docs_show_the_real_validation_error_shape():
    openapi = client.get("/api/openapi.json").json()

    schema = openapi["paths"]["/api/test/form"]["post"]["responses"]["422"]["content"]["application/json"]["schema"]
    assert schema["$ref"] == "#/components/schemas/ErrorResponse"
