"""Runs inside the jacop_java image only. Candidate code never runs on the host.

A submission is one Java file declaring a class `Submission` with
`static Model build(JSONObject instance, Store store)`. It is compiled with one
`javac` call against JaCoP, org.json and the harness jar baked into the image,
then `dcp.jacop.Runner` loads it, solves, and owns the JSONL protocol on stdout.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.path.insert(0, "/opt/runner")
from runtime import finish

CLASSPATH = "/opt/jacop/jacop.jar:/opt/jacop/json.jar:/opt/jacop/dcp-jacop.jar"
# One CPU, a 128-process cap and a read-only root: a serial collector, few JIT
# threads and no perf-data file under /tmp keep the JVM inside all three. The
# heap is sized by heap() from the run's memory limit in the request rather
# than as a share of the memory the JVM detects: where the engine bounds the
# run from outside the container's own cgroup, the JVM sees the host's memory,
# and an exhausted heap would end as a kernel kill instead of an
# OutOfMemoryError.
STACK_MB = 256
RESERVE_MB = 384  # metaspace, code cache, GC tables, the Python runner
JVM = ["-XX:+UseSerialGC", "-XX:CICompilerCount=2", "-XX:-UsePerfData",
       f"-Xss{STACK_MB}m", "-Djava.io.tmpdir=/tmp"]


def heap(request):
    """The -Xmx flag for the run's memory limit (`memory_mb` in the request).

    The heap gets the whole limit less a fixed reserve: the 256 MB main-thread
    stack (-Xss), and 384 MB for metaspace, the JIT's code cache, GC tables and
    this Python runner. Those do not grow with the heap, so the reserve is fixed
    rather than a share; without it an exhausted heap would end as a kernel kill
    instead of the OutOfMemoryError the driver reports. A request without the
    field keeps the 1400 MB heap that fitted the former fixed 2 GiB limit.
    """
    memory = request.get("memory_mb")
    if not isinstance(memory, int) or isinstance(memory, bool) or memory <= 0:
        return "-Xmx1400m"
    return f"-Xmx{max(256, memory - STACK_MB - RESERVE_MB)}m"


def main():
    request = json.loads(Path("/input/request.json").read_text())
    if request.get("legacy"):
        return finish("unsupported", "This integration has no legacy submission format")
    if not Path("/input/model.java").is_file():
        return finish("error", "No submission was staged at /input/model.java")

    # A public class has to live in a file of its own name, so the submission
    # is copied to Submission.java before compiling.
    source = Path("/tmp/src/Submission.java")
    source.parent.mkdir(parents=True)
    shutil.copyfile("/input/model.java", source)
    before = time.monotonic()
    command = ["javac", *(f"-J{flag}" for flag in JVM[:3]), "-encoding", "UTF-8", "-nowarn",
               "-cp", CLASSPATH, "-d", "/tmp/classes", str(source)]
    try:
        result = subprocess.run(command, stdout=sys.stderr, stderr=sys.stderr,
                                timeout=request["compilation_timeout"])
    except subprocess.TimeoutExpired:
        return finish("compilation_error", "Compilation timed out")
    if result.returncode:
        return finish("compilation_error", "Java compilation failed; see stderr")
    if not Path("/tmp/classes/Submission.class").is_file():
        return finish("compilation_error", "The submission declares no top-level class Submission")
    print(f"Compilation: {time.monotonic() - before:.3f}s", file=sys.stderr)

    # The runner owns the solution/status protocol and its own solve budget; the
    # timeout here is the outer guard for a search that ignores it.
    try:
        result = subprocess.run(["java", *JVM, heap(request), "-cp", f"/tmp/classes:{CLASSPATH}", "dcp.jacop.Runner"],
                                input=json.dumps(request), text=True,
                                timeout=request["execution_timeout"] + 5)
    except subprocess.TimeoutExpired:
        return finish("timeout", "Java execution exceeded limit")
    if result.returncode:
        return finish("error", f"Java process exited {result.returncode}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        import traceback
        traceback.print_exc(file=sys.stderr)
        finish("error", str(error))
