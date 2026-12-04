from app.core.security import hash_password, verify_password
from app.utils.markdown import render_markdown


def test_password_roundtrip():
    h = hash_password("s3cret")
    assert verify_password("s3cret", h)
    assert not verify_password("wrong", h)
    assert not verify_password("x", None)


def test_markdown_is_sanitised():
    html = render_markdown("**hi** <script>alert(1)</script> [x](javascript:alert(1))")
    assert "<strong>hi</strong>" in html
    assert "<script" not in html
    assert "javascript:" not in html
