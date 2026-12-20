FROM ghcr.io/astral-sh/uv@sha256:22fbda6ef3b6466750a6fb1c7ce1d23a2a63a53be91e03d408b6e4274753998d AS uv
FROM docker.io/library/python@sha256:8fb4cfa1a2616d7b8e0c2175cc6ad68f5729c34ea8488c0b360d2934b7be9024 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_NO_CONFIG=1 UV_KEYRING_PROVIDER=disabled UV_NO_ENV_FILE=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /workspace
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-build --no-install-project
RUN python -c "import urllib.request,hashlib,pathlib; b=urllib.request.urlopen('https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem', timeout=20).read(); hashlib.sha256(b).hexdigest() == '90a6f1a7978a1b1b096dca6c57511ca48d3b8cf052f8e704baf358f34ea2f21b' or exit(1); pathlib.Path('rds.pem').write_bytes(b)"

FROM build AS checks
RUN uv sync --locked --all-groups --no-build --no-install-project
ENV PATH="/workspace/.venv/bin:$PATH" PYTHONPATH=/workspace/src

FROM docker.io/library/python@sha256:8fb4cfa1a2616d7b8e0c2175cc6ad68f5729c34ea8488c0b360d2934b7be9024
WORKDIR /app
COPY --from=build /workspace/.venv /workspace/.venv
COPY --from=build /workspace/rds.pem /app/rds.pem
COPY src/ /app/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 AWS_EC2_METADATA_DISABLED=true
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/workspace/.venv/bin/python","-m","pilot"]
CMD ["serve"]
