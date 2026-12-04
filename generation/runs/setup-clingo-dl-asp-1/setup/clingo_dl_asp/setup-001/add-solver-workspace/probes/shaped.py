import sys, json, tempfile, pathlib
sys.path.insert(0, "solvers/clingo_dl/asp")
import readiness_test as r
from evaluation import evaluate
if __name__ == "__main__":
    d = pathlib.Path(tempfile.mkdtemp()); p = d/"m.lp"; p.write_text(r.SHAPED)
    res = evaluate(p, "readiness", r.SOLVER, reference_source=r.SHAPED_REFERENCE, instances=[r.SHAPED_INSTANCE], instance_count=2)
    print(res["accepted"], res["reason"], json.dumps(res.get("detail"))[:500])
    for i in res["instances"]: print(json.dumps(i)[:700])
