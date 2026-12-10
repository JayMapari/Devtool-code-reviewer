import hashlib
import hmac

from app.security import verify_github_signature


def test_valid_github_signature():
    body = b'{"action":"opened"}'
    secret = "local-secret"
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_github_signature(body, signature, secret)


def test_invalid_or_missing_signature_is_rejected():
    body = b"payload"
    assert not verify_github_signature(body, None, "secret")
    assert not verify_github_signature(body, "sha1=wrong", "secret")
    assert not verify_github_signature(body, "sha256=wrong", "secret")
