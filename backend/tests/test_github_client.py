import base64
import json

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.github.client import ANALYSIS_PERMISSIONS, GitHubClient, GitHubError, GitHubUnavailable, TooLarge


@pytest.fixture(scope="module")
def key():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
    return private.public_key(), base64.b64encode(pem).decode()


def test_token_is_scoped_to_one_repository_and_read_only(key):
    public, private_b64 = key

    def handler(request):
        claims = jwt.decode(request.headers["authorization"].split()[1], public, algorithms=["RS256"])
        assert claims["iss"] == "123" and claims["exp"] - claims["iat"] <= 600
        assert request.url.path == "/app/installations/5/access_tokens"
        assert json.loads(request.content) == {
            "repository_ids": [9], "permissions": {"contents": "read", "pull_requests": "read"}}
        return httpx.Response(201, json={"token": "t"})

    GitHubClient.for_installation("123", private_b64, 5, 9, ANALYSIS_PERMISSIONS,
                                  httpx.MockTransport(handler))


def client_returning(response):
    return GitHubClient("t", httpx.MockTransport(lambda _: response))


@pytest.mark.parametrize("response,wait", [
    (httpx.Response(429, headers={"retry-after": "17"}), 17),
    (httpx.Response(403, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "0"}), 1),
    (httpx.Response(502), 60),
])
def test_rate_limits_and_outages_are_retryable(response, wait):
    with pytest.raises(GitHubUnavailable) as error:
        client_returning(response).compare_files("me/demo", "a", "b")
    assert error.value.retry_after == wait


def test_plain_403_is_not_retried():
    with pytest.raises(GitHubError) as error:
        client_returning(httpx.Response(403)).blob("me/demo", "a" * 40, 10)
    assert not isinstance(error.value, GitHubUnavailable)


def test_blob_download_is_capped():
    with pytest.raises(TooLarge):
        client_returning(httpx.Response(200, content=b"x" * 11)).blob("me/demo", "a" * 40, 10)
