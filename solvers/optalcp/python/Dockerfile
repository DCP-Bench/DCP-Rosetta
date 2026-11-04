# The OptalCP Python API, from its public repository at a tag. The solver itself is not in
# this image: the academic or full edition is a licensed install that the evaluator mounts
# read-only at /run/licence/optalcp (metadata.json `licence`), and PYTHONPATH finds it there.
# The Preview edition is not installed: it reports no solution values.
FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && pip install --no-cache-dir "git+https://github.com/ScheduleOpt/optalcp-py@v2026.4.0" \
    && apt-get purge -y --auto-remove git \
    && rm -rf /var/lib/apt/lists/*
COPY runner/runtime.py /opt/runner/runtime.py
COPY solvers/optalcp/python/run.py /opt/runner/run.py
ENTRYPOINT ["python", "/opt/runner/run.py"]
