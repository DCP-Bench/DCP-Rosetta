FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7
COPY --from=mambaorg/micromamba:2.0.5@sha256:8d0d4cad074afe3ac93b58dce88bd2659153d3fa6de3a6968f501710e8d3c832 /bin/micromamba /usr/local/bin/micromamba
COPY --chmod=0755 solvers/apt-snapshot.sh /usr/local/bin/apt-snapshot
RUN apt-snapshot 20261118T082434Z && apt-get update && apt-get install -y --no-install-recommends g++=4:12.2.0-3 make=4.3-4.1 cmake=3.25.1-1 nlohmann-json3-dev=3.11.2-2 && rm -rf /var/lib/apt/lists/*
# clingo and clingo-dl (libraries, headers and CMake packages) from conda-forge, by the hashes of the lock.
COPY solvers/clingo_dl/cpp/conda-lock.txt /opt/conda-lock.txt
RUN micromamba create -y -p /opt/clingo -f /opt/conda-lock.txt && micromamba clean -a -y
COPY --chmod=0755 solvers/clingo_dl/cpp/cpp /opt/cpp
COPY --chmod=0755 runner/runtime.py solvers/clingo_dl/cpp/run.py /opt/runner/
ENV CMAKE_PREFIX_PATH=/opt/clingo
ENTRYPOINT ["python", "/opt/runner/run.py"]
