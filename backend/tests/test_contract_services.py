import pytest

from app.modules.contract import services as contract_services


def test_normalize_path_and_domain_of():
    assert contract_services.normalize_path("/a/b/") == "/a/b"
    assert contract_services.normalize_path("/a/{id}/b/") == "/a/{}/b"
    assert contract_services.normalize_path("/") == "/"
    assert contract_services.domain_of("", "/api/v1/resource/list") == "resource"
    assert contract_services.domain_of("robot", "/anything") == "robot"


def test_compute_digest_is_stable():
    op = {"method": "GET", "raw_path": "/x", "auth": "none", "auth_headers": [],
          "params": [], "errors": [], "pagination_style": "none"}
    assert contract_services.compute_digest(op) == contract_services.compute_digest(dict(op))
    assert contract_services.compute_digest(op).startswith("sha256:")
