"""Send a signed, made-up pull_request event to a local server.

Usage: GITHUB_WEBHOOK_SECRET=... python scripts/send_test_webhook.py [delivery-id]
"""
import hashlib
import hmac
import json
import os
import sys
import urllib.request
import uuid

secret = os.environ["GITHUB_WEBHOOK_SECRET"].encode()
body = json.dumps({
    "action": "opened",
    "pull_request": {"number": 1, "title": "Local test", "state": "open",
                     "base": {"sha": "a" * 40}, "head": {"sha": "b" * 40}},
    "repository": {"id": 1, "full_name": "local/test", "private": True},
    "installation": {"id": 1},
}).encode()
request = urllib.request.Request(
    "http://127.0.0.1:8000/webhooks/github", data=body, headers={
        "Content-Type": "application/json",
        "X-GitHub-Event": "pull_request",
        "X-GitHub-Delivery": sys.argv[1] if len(sys.argv) > 1 else str(uuid.uuid4()),
        "X-Hub-Signature-256": "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest(),
    })
with urllib.request.urlopen(request, timeout=10) as response:
    print(response.status, response.read().decode())
