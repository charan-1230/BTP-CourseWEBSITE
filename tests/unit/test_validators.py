import pytest

from app.core.exceptions import ValidationFailed
from app.utils.validators import (normalize_doi, normalize_email, parse_reference_links, validate_github_username,
                                  validate_url)


def test_doi_is_normalised_bare_lowercase():
    assert normalize_doi("https://doi.org/10.1234/ABC.1") == "10.1234/abc.1"
    assert normalize_doi("  ") is None
    with pytest.raises(ValidationFailed):
        normalize_doi("not-a-doi")


def test_url_rejects_unsafe_schemes():
    assert validate_url("https://example.com/p.pdf")
    for bad in ("javascript:alert(1)", "ftp://x.org", "example.com", ""):
        with pytest.raises(ValidationFailed):
            validate_url(bad)


def test_email_lowercased():
    assert normalize_email(" A@B.com ") == "a@b.com"


def test_github_username():
    assert validate_github_username("octo-cat") == "octo-cat"
    with pytest.raises(ValidationFailed):
        validate_github_username("-bad")


def test_reference_links_limit_and_scheme():
    assert parse_reference_links("https://a.org\n\nhttps://b.org", 20) == "https://a.org\nhttps://b.org"
    with pytest.raises(ValidationFailed):
        parse_reference_links("http://insecure.org", 20)
    with pytest.raises(ValidationFailed):
        parse_reference_links("\n".join(["https://a.org"] * 3), 2)
