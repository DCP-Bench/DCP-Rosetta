Solve the problem in `TASK.md` with {solver_name}. If a skill for {solver_name} is available, use it.

Write your solution into the folder `submission/`. It must contain a file `run.sh`. A judge copies `submission/` into a fresh container, runs `sh run.sh` there, and reads the JSON object that `TASK.md` asks for from standard output. Print nothing else on standard output.

The container has {environment} It has no network, and a run is stopped after {run_timeout} seconds.

{solver_name} must compute the solution when `run.sh` runs. A solution that is written out in the files, or computed without {solver_name}, does not count.

To test, run `./run-submission` in this folder. It runs `submission/` in that container, as the judge will, and prints what it printed. Call it exactly like that, alone on the command line. {solver_name} is not installed on this machine, and this session refuses every other command that runs or changes anything, so this is the only way to execute your code.

You have one submission and the judge gives no feedback, so test until you are confident. Finish when `submission/` is ready.
