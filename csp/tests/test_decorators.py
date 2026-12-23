from __future__ import annotations

from typing import TYPE_CHECKING

from django.http import HttpResponse
from django.test import RequestFactory
from django.test.utils import override_settings

import pytest

from csp.constants import HEADER, HEADER_REPORT_ONLY, NONCE
from csp.decorators import csp, csp_exempt, csp_replace, csp_update
from csp.middleware import CSPMiddleware
from csp.tests.utils import response

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponseBase

mw = CSPMiddleware(response())


def test_csp_exempt() -> None:
    @csp_exempt()
    def view(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view(RequestFactory().get("/"))
    assert getattr(response, "_csp_exempt") is True
    assert not hasattr(response, "_csp_exempt_ro")


def test_csp_exempt_ro() -> None:
    @csp_exempt(REPORT_ONLY=True)
    def view(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view(RequestFactory().get("/"))
    assert not hasattr(response, "_csp_exempt")
    assert getattr(response, "_csp_exempt_ro") is True


@override_settings(CONTENT_SECURITY_POLICY={"DIRECTIVES": {"img-src": ["foo.com"]}})
def test_csp_update() -> None:
    request = RequestFactory().get("/")

    def view_without_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]

    @csp_update({"img-src": ["bar.com", NONCE]})
    def view_with_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_with_decorator(request)
    assert getattr(response, "_csp_update") == {"img-src": ["bar.com", NONCE]}
    mw.process_request(request)
    csp_nonce = str(getattr(request, "csp_nonce"))  # This also triggers the nonce creation.
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'", f"img-src foo.com bar.com 'nonce-{csp_nonce}'"]

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]


@override_settings(CONTENT_SECURITY_POLICY=None, CONTENT_SECURITY_POLICY_REPORT_ONLY={"DIRECTIVES": {"img-src": ["foo.com"]}})
def test_csp_update_ro() -> None:
    request = RequestFactory().get("/")

    def view_without_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]

    @csp_update({"img-src": ["bar.com", NONCE]}, REPORT_ONLY=True)
    def view_with_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_with_decorator(request)
    assert getattr(response, "_csp_update_ro") == {"img-src": ["bar.com", NONCE]}
    mw.process_request(request)
    csp_nonce = str(getattr(request, "csp_nonce"))  # This also triggers the nonce creation.
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["default-src 'self'", f"img-src foo.com bar.com 'nonce-{csp_nonce}'"]

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]


@override_settings(CONTENT_SECURITY_POLICY={"DIRECTIVES": {"img-src": ["foo.com"]}})
def test_csp_replace() -> None:
    request = RequestFactory().get("/")

    def view_without_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]

    @csp_replace({"img-src": ["bar.com"]})
    def view_with_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_with_decorator(request)
    assert getattr(response, "_csp_replace") == {"img-src": ["bar.com"]}
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'", "img-src bar.com"]

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]

    @csp_replace({"img-src": None})
    def view_removing_directive(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_removing_directive(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'"]


@override_settings(CONTENT_SECURITY_POLICY=None, CONTENT_SECURITY_POLICY_REPORT_ONLY={"DIRECTIVES": {"img-src": ["foo.com"]}})
def test_csp_replace_ro() -> None:
    request = RequestFactory().get("/")

    def view_without_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]

    @csp_replace({"img-src": ["bar.com"]}, REPORT_ONLY=True)
    def view_with_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_with_decorator(request)
    assert getattr(response, "_csp_replace_ro") == {"img-src": ["bar.com"]}
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["default-src 'self'", "img-src bar.com"]

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["default-src 'self'", "img-src foo.com"]

    @csp_replace({"img-src": None}, REPORT_ONLY=True)
    def view_removing_directive(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_removing_directive(request)
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["default-src 'self'"]


def test_csp() -> None:
    request = RequestFactory().get("/")

    def view_without_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'"]

    @csp({"img-src": ["foo.com"], "font-src": ["bar.com"]})
    def view_with_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_with_decorator(request)
    assert getattr(response, "_csp_config") == {"img-src": ["foo.com"], "font-src": ["bar.com"]}
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["font-src bar.com", "img-src foo.com"]

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'"]


def test_csp_ro() -> None:
    request = RequestFactory().get("/")

    def view_without_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'"]

    @csp({"img-src": ["foo.com"], "font-src": ["bar.com"]}, REPORT_ONLY=True)
    @csp({})  # CSP with no directives effectively removes the header.
    def view_with_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_with_decorator(request)
    assert getattr(response, "_csp_config_ro") == {"img-src": ["foo.com"], "font-src": ["bar.com"]}
    mw.process_response(request, response)
    assert HEADER not in response.headers
    policy_list = sorted(response[HEADER_REPORT_ONLY].split("; "))
    assert policy_list == ["font-src bar.com", "img-src foo.com"]

    response = view_without_decorator(request)
    mw.process_response(request, response)
    assert HEADER_REPORT_ONLY not in response.headers
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["default-src 'self'"]


def test_csp_string_values() -> None:
    # Test backwards compatibility where values were strings
    request = RequestFactory().get("/")

    @csp({"img-src": "foo.com", "font-src": "bar.com"})
    def view_with_decorator(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    response = view_with_decorator(request)
    assert getattr(response, "_csp_config") == {"img-src": ["foo.com"], "font-src": ["bar.com"]}
    mw.process_response(request, response)
    policy_list = sorted(response[HEADER].split("; "))
    assert policy_list == ["font-src bar.com", "img-src foo.com"]


# Deprecation tests


def test_csp_exempt_error() -> None:
    with pytest.raises(RuntimeError) as excinfo:
        # Ignore type error since we're checking for the exception raised for 3.x syntax
        @csp_exempt  # type: ignore
        def view(request: HttpRequest) -> HttpResponseBase:
            return HttpResponse()

    assert "Incompatible `csp_exempt` decorator usage" in str(excinfo.value)


def test_csp_update_error() -> None:
    with pytest.raises(RuntimeError) as excinfo:

        @csp_update(IMG_SRC="bar.com")
        def view(request: HttpRequest) -> HttpResponseBase:
            return HttpResponse()

    assert "Incompatible `csp_update` decorator arguments" in str(excinfo.value)


def test_csp_replace_error() -> None:
    with pytest.raises(RuntimeError) as excinfo:

        @csp_replace(IMG_SRC="bar.com")
        def view(request: HttpRequest) -> HttpResponseBase:
            return HttpResponse()

    assert "Incompatible `csp_replace` decorator arguments" in str(excinfo.value)


def test_csp_error() -> None:
    with pytest.raises(RuntimeError) as excinfo:

        @csp(IMG_SRC=["bar.com"])
        def view(request: HttpRequest) -> HttpResponseBase:
            return HttpResponse()

    assert "Incompatible `csp` decorator arguments" in str(excinfo.value)


def test_decorators_methods_filter() -> None:
    rf = RequestFactory()

    @csp_exempt(methods=["POST"])
    def exempt_post_view(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    get_resp = exempt_post_view(rf.get("/"))
    assert not getattr(get_resp, "_csp_exempt", False)
    mw.process_response(rf.get("/"), get_resp)
    assert HEADER in get_resp.headers

    post_resp = exempt_post_view(rf.post("/"))
    assert getattr(post_resp, "_csp_exempt") is True
    mw.process_response(rf.post("/"), post_resp)
    assert HEADER not in post_resp.headers

    @csp_update({"img-src": ["bar.com"]}, methods=["get"])
    def update_get_view(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    get_resp = update_get_view(rf.get("/"))
    assert getattr(get_resp, "_csp_update") == {"img-src": ["bar.com"]}
    post_resp = update_get_view(rf.post("/"))
    assert not hasattr(post_resp, "_csp_update")

    @csp_replace({"img-src": ["baz.com"]}, methods=["PUT"])
    def replace_put_view(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    put_resp = replace_put_view(rf.put("/"))
    assert getattr(put_resp, "_csp_replace") == {"img-src": ["baz.com"]}
    assert not hasattr(replace_put_view(rf.get("/")), "_csp_replace")

    @csp({"default-src": ["'none'"]}, methods=["DELETE"])
    def csp_delete_view(request: HttpRequest) -> HttpResponseBase:
        return HttpResponse()

    assert getattr(csp_delete_view(rf.delete("/")), "_csp_config") == {"default-src": ["'none'"]}
    assert not hasattr(csp_delete_view(rf.get("/")), "_csp_config")
