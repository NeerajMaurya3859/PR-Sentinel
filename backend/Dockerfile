FROM python:3.13-slim
WORKDIR /srv

# Semgrep gets its own virtualenv so its pinned dependencies cannot clash with ours.
RUN python -m venv /opt/semgrep && /opt/semgrep/bin/pip install --no-cache-dir semgrep==1.189.0 \
    && ln -s /opt/semgrep/bin/semgrep /usr/local/bin/semgrep

# Gitleaks binary, checked against a pinned SHA-256.
RUN set -e; case "$(uname -m)" in \
      x86_64) arch=x64; sum=79a3ab579b53f71efd634f3aaf7e04a0fa0cf206b7ed434638d1547a2470a66e ;; \
      aarch64) arch=arm64; sum=b4cbbb6ddf7d1b2a603088cd03a4e3f7ce48ee7fd449b51f7de6ee2906f5fa2f ;; \
      *) echo "unsupported architecture"; exit 1 ;; \
    esac; \
    python -c "import urllib.request,sys; urllib.request.urlretrieve(sys.argv[1], '/tmp/g.tgz')" \
      "https://github.com/gitleaks/gitleaks/releases/download/v8.30.0/gitleaks_8.30.0_linux_$arch.tar.gz"; \
    echo "$sum  /tmp/g.tgz" | sha256sum -c -; \
    tar -xzf /tmp/g.tgz -C /usr/local/bin gitleaks; rm /tmp/g.tgz

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ai /opt/sentinel-ai
RUN pip install --no-cache-dir /opt/sentinel-ai
COPY backend .
RUN useradd --system sentinel
USER sentinel
CMD ["sh","-c","uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
