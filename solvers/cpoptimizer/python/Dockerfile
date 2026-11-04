# The cplex 22.2.0.1 wheel is the CPLEX Community Edition. Besides the CPLEX
# library it ships the CP Optimizer Community Edition as the `cpoptimizer`
# executable, which docplex.cp runs as a subprocess. No licence file and no
# network are needed at run time. A machine with a CPLEX Optimization Studio
# install binds that install at run time instead (metadata.json `licence`); the
# image never holds it.
FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7
COPY solvers/cpoptimizer/python/requirements.txt /opt/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /opt/requirements.txt
COPY runner/runtime.py /opt/runner/runtime.py
COPY solvers/cpoptimizer/python/run.py /opt/runner/run.py
ENTRYPOINT ["python", "/opt/runner/run.py"]
