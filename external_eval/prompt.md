Solve the problem in `TASK.md` with {solver_name}. If a skill for {solver_name} is available, use it.

Write your solution into the folder `submission/` using relative paths (such as `submission/run.sh`). It must contain a file `run.sh`. A judge copies `submission/` into a fresh container, runs `sh run.sh` there, and reads the JSON object that `TASK.md` asks for from standard output. Print nothing else on standard output.

The container has {environment} It has no network. Do not set an internal time limit inside your solver call.

{solver_name} must compute the solution when `run.sh` runs. A solution that is written out in the files, or computed without {solver_name}, does not count.

The model must work for every instance of the problem, not only the ones you test: take all sizes and values from the instance and do not tune it to the test results. Check a found solution against every rule of the problem: a model missing a constraint still reports an optimum.

To test, run `./run-submission` in this folder. It runs `submission/` in that container, as the judge will, and prints what it printed. Call it exactly like that, alone on the command line. No solver or local documentation is installed on this host, and this session refuses every other command that runs or changes anything, so `./run-submission` is the only execution channel. Write an actual {solver_name} model in `submission/run.sh` before running `./run-submission` (do not use `submission/run.sh` for exploratory probe scripts).

You have one submission and the judge gives no feedback, so test until you are confident. Finish when `submission/` is ready.
