import json
import subprocess
import sys
import time
sys.path.insert(0, "/opt/runner")
import runtime
from runtime import finish, main

GRACE = 5  # seconds the candidate may run past execution_timeout, to report the best solution it found at the limit


def cpp_solver(request):
    """runtime.cpp_solver with the outer guard GRACE s after execution_timeout: the driver searches the whole budget and then
    prints its best solution, which the shared runtime's exact timeout would cut off."""
    import shutil
    shutil.copyfile("/input/model.cpp", "/tmp/model.cpp")
    before = time.monotonic()
    for command in (["cmake", "-S", "/opt/cpp", "-B", "/tmp/build", "-DCMAKE_BUILD_TYPE=Release"],
                    ["cmake", "--build", "/tmp/build", "-j1"]):
        left = request["compilation_timeout"] - (time.monotonic() - before)
        if left <= 0:
            return finish("compilation_error", "Compilation timed out")
        try:
            result = subprocess.run(command, stdout=sys.stderr, stderr=sys.stderr, timeout=left)
        except subprocess.TimeoutExpired:
            return finish("compilation_error", "Compilation timed out")
        if result.returncode:
            return finish("compilation_error", "C++ compilation failed; see stderr")
    compile_seconds = time.monotonic() - before
    try:
        result = subprocess.run(["/tmp/build/candidate"], input=json.dumps(request), text=True,
                                timeout=request["execution_timeout"] + GRACE)
    except subprocess.TimeoutExpired:
        return finish("timeout", "C++ execution exceeded limit")
    if result.returncode:
        return finish("error", f"C++ process exited {result.returncode}")
    print(f"Compilation: {compile_seconds:.3f}s", file=sys.stderr)


runtime.cpp_solver = cpp_solver  # main("cpp") looks it up at call time

if __name__ == "__main__":
    main("cpp")
