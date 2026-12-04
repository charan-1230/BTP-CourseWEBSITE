from app.core.security import csrf_matches, new_csrf_token


def test_tokens_are_unique_and_match_only_when_equal():
    a, b = new_csrf_token(), new_csrf_token()
    assert a != b
    assert csrf_matches(a, a)
    assert not csrf_matches(a, b)
    assert not csrf_matches(None, None)
    assert not csrf_matches(a, "")
