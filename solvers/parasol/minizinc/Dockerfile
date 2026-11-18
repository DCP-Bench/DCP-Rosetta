# Parasol-e, the portfolio Parasol submitted to the MiniZinc Challenge 2026 (Open category, eligible solvers
# only): upstream's own release image, which holds Parasol 1.6.1, MiniZinc 2.9.7 and the portfolio's
# solvers, pinned by digest.
FROM ghcr.io/portfolio-solver-platform/parasol-challenge-eligible:1.6.1@sha256:c8791c06b1180dbaa0aa758c68c7992d769c8c83b95a9b776f51add300a7e6d6
# Upstream runs as root. The evaluator's unprivileged user needs to reach what lives under /root: the Python
# of /opt/venv (a symlink into /root/.local, which the Choco wrapper calls as python3) and Parasol's
# solver cache. Traversal only: the directory itself stays unlistable.
RUN chmod 711 /root
ENV XDG_CACHE_HOME=/root/.cache
# Upstream gives MiniZinc the Gurobi library through root's user configuration, which the evaluator's user does
# not read; put the same default in the global one.
RUN python3 -c "import json; p = '/usr/local/share/minizinc/Preferences.json'; c = json.load(open(p)); \
c['solverDefaults'].append(['org.minizinc.mip.gurobi', '--gurobi-dll', '/opt/gurobi/lib/libgurobi.so']); \
json.dump(c, open(p, 'w'), indent=2)"
COPY runner/runtime.py runner/licence_relay.py /opt/runner/
COPY solvers/parasol/minizinc/run.py /opt/runner/run.py
WORKDIR /app
ENTRYPOINT ["python", "/opt/runner/run.py"]
