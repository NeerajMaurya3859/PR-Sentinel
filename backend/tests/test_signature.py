from app.github.signature import verify_signature

# Test vector published in GitHub's webhook documentation.
BODY = b"Hello, World!"
SECRET = "It's a Secret to Everybody"
GOOD = "sha256=757107ea0eb2509fc211221cce984b8a37570b6d7586c22c46f4379c8b043e17"


def test_accepts_github_vector():
    assert verify_signature(SECRET, BODY, GOOD)


def test_rejects_changed_body_wrong_secret_and_missing_header():
    assert not verify_signature(SECRET, BODY + b"!", GOOD)
    assert not verify_signature("other", BODY, GOOD)
    assert not verify_signature(SECRET, BODY, None)
    assert not verify_signature(SECRET, BODY, GOOD.removeprefix("sha256="))
