import json

from django.test import RequestFactory
from rest_framework import exceptions, serializers

from modules.core.errors import ApiError, exception_handler, server_error

SHAPE = {"code", "message", "fields", "details"}


def test_api_error_keeps_its_code_status_and_details():
    error = ApiError("bed_taken", "Someone else took this bed.", status=409, details={"a": 1})
    response = exception_handler(error, {})
    assert response.status_code == 409
    assert response.data == {
        "code": "bed_taken",
        "message": "Someone else took this bed.",
        "fields": {},
        "details": {"a": 1},
    }


def test_validation_errors_are_listed_by_field():
    class Form(serializers.Serializer):
        nickname = serializers.CharField()

    form = Form(data={})
    try:
        form.is_valid(raise_exception=True)
    except exceptions.ValidationError as error:
        response = exception_handler(error, {})
    assert response.status_code == 400
    assert response.data["code"] == "invalid"
    assert list(response.data["fields"]) == ["nickname"]


def test_every_framework_error_has_the_same_shape():
    for error in (
        exceptions.NotAuthenticated(),
        exceptions.PermissionDenied(),
        exceptions.NotFound(),
        exceptions.MethodNotAllowed("PUT"),
        exceptions.Throttled(wait=3),
    ):
        assert set(exception_handler(error, {}).data) == SHAPE


def test_unknown_address_answers_in_the_same_shape(client):
    response = client.get("/api/v1/nothing-here")
    assert response.status_code == 404
    assert set(response.json()) == SHAPE


def test_server_error_reveals_nothing():
    response = server_error(RequestFactory().get("/"))
    assert response.status_code == 500
    body = json.loads(response.content)
    assert set(body) == SHAPE
    assert body["details"] == {}
