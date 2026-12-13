FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    AGENT_INSPECTOR=false AGENT_MAILBOX=true MS_TELEMETRY_ENABLED=false
WORKDIR /app
COPY requirements-linux.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements-linux.txt && uv --version
COPY pyproject.toml AGENT_PROFILE.md ./
COPY src/ src/
RUN python -m pip install --no-cache-dir --no-deps . && python -m pip check \
    && python -c "import fixproof.agent.server" \
    && useradd --create-home --uid 10001 fixproof \
    && mkdir /app/runtime && chown fixproof:fixproof /app /app/runtime
USER fixproof
ENV FIXPROOF_LOG=/app/runtime/trials.jsonl
CMD ["python", "-m", "fixproof.agent.server"]
