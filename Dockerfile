ARG PYTHON_VERSION
FROM dhi.io/python:${PYTHON_VERSION}-sfw-dev AS builder
COPY --from=dhi.io/uv:0.13-dev /usr/local/bin/uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-python-downloads

COPY . /app

FROM dhi.io/python:${PYTHON_VERSION} AS runtime
WORKDIR /app

# Copy the whole prepared app tree including its permsissions from the builder stage
COPY --from=builder /app /app

ARG SITE_PAGE_LASTMOD="{}"
ENV SITE_PAGE_LASTMOD=${SITE_PAGE_LASTMOD}
ENV PATH="/app/.venv/bin:$PATH"
ENTRYPOINT ["gunicorn"]
CMD ["--chdir", "/app", "-b", "0.0.0.0:8080", "--workers=10", "--preload", "app:server"]
