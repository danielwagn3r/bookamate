# The bookamate-mcp container image (ADR 0015): the local stdio server, for MCP clients
# that start a server as `docker run -i --rm …`. No remote server, no secrets inside:
# the BOOKAMATE_* variables come from `docker run -e` at runtime.
#
# release.yml builds it from the release's own wheels, the bytes uploaded to PyPI. The
# build context is not this repository but a folder holding those two wheels and
# requirements.txt, the locked dependencies with hashes (`uv export`); see
# .github/actions/image-context.
#
# Both stages name the base by digest; Dependabot keeps the two lines in step.

FROM python:3.15-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e AS build
RUN python -m venv --without-pip /opt/venv
COPY requirements.txt /tmp/dist/
# Hashes checked; no dependency resolution beyond the lock.
RUN python -m pip --python /opt/venv/bin/python install --no-cache-dir --no-deps \
      --require-hashes -r /tmp/dist/requirements.txt
COPY *.whl /tmp/dist/
RUN python -m pip --python /opt/venv/bin/python install --no-cache-dir --no-deps /tmp/dist/*.whl

FROM python:3.15-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
ARG VERSION
# The MCP Registry reads this label to accept the image as the server's (ADR 0003);
# scripts/check_server_json.py checks it against server.json's name.
LABEL io.modelcontextprotocol.server.name="name.wagners/bookamate-mcp"
LABEL org.opencontainers.image.title="bookamate-mcp" \
      org.opencontainers.image.description="Unofficial local MCP server for the bookamat API, over stdio" \
      org.opencontainers.image.source="https://github.com/danielwagn3r/bookamate" \
      org.opencontainers.image.url="https://github.com/danielwagn3r/bookamate#readme" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${VERSION}"
COPY --from=build /opt/venv /opt/venv
# No .pyc writes, so the image runs with --read-only.
ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 65532:65532
# Exec form: the server itself is PID 1 and receives the container's signals.
ENTRYPOINT ["bookamate-mcp"]
