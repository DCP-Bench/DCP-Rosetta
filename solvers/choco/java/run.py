"""Runs inside the choco_java image only. Candidate code never runs on the host.

The submission is one Java file declaring `public class Submission` with
`public static void build(Instance inst, Model model, Outputs out)`. It is
compiled with javac against Choco, Gson and the prebuilt driver in
/opt/java/dcp.jar, then dcp.Main runs it and owns the runner protocol.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.path.insert(0, "/opt/runner")
from runtime import finish

CLASSPATH = "/opt/java/dcp.jar:/opt/java/choco-solver.jar:/opt/java/gson.jar"
# One CPU and 128 processes in the container: a single-threaded JVM with a
# serial collector. The heap is sized from the run's memory limit by heap():
# the JVM cannot be trusted to detect the limit itself, since an engine may
# bound the run from outside the container's own cgroup.
JVM = ["-XX:+UseSerialGC", "-XX:ActiveProcessorCount=1", "-XX:-UsePerfData", "-Xshare:auto"]
JAVAC = ["javac", "-J-XX:+UseSerialGC", "-J-XX:ActiveProcessorCount=1", "-J-XX:TieredStopAtLevel=1",
         "-J-XX:-UsePerfData", "-J-Xmx512m", "-encoding", "UTF-8", "-nowarn", "-cp", CLASSPATH,
         "-d", "/tmp/classes", "/tmp/src/Submission.java"]
STACK_MB = 256
RESERVE_MB = 384  # metaspace, code cache, GC tables, the Python runner
RUN = ["java", *JVM, f"-Xss{STACK_MB}m", "-cp", "/tmp/classes:" + CLASSPATH, "dcp.Main"]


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
    # javac requires a public class to live in a file of its own name.
    Path("/tmp/src").mkdir()
    Path("/tmp/classes").mkdir()
    shutil.copyfile("/input/model.java", "/tmp/src/Submission.java")

    before = time.monotonic()
    try:
        result = subprocess.run(JAVAC, stdout=sys.stderr, stderr=sys.stderr, timeout=request["compilation_timeout"])
    except subprocess.TimeoutExpired:
        return finish("compilation_error", "Compilation timed out")
    if result.returncode:
        return finish("compilation_error", "Java compilation failed; see stderr")
    print(f"Compilation: {time.monotonic() - before:.3f}s", file=sys.stderr)

    # The driver owns the solution/status protocol and its own deadline; the
    # timeout here is the outer guard for a process that ignores it.
    try:
        result = subprocess.run([*RUN[:1], heap(request), *RUN[1:]], input=json.dumps(request), text=True,
                                timeout=request["execution_timeout"] + 15)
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
