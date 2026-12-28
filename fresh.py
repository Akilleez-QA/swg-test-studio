"""W1 requests and assigns. The named tester creates and runs one fresh observation."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().with_name("disposable")))
import fresh_queue as q


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    actions=parser.add_subparsers(dest="action",required=True)
    for name in ("request","status","assign","run","collect","corrected","scout826"):
        cmd=actions.add_parser(name,allow_abbrev=False)
        cmd.add_argument("--case",required=name!="status")
        if name in ("assign","collect","corrected","scout826"):
            cmd.add_argument("--expected",required=True)
        if name=="collect":
            cmd.add_argument("--outcome",choices=["pass","fail","partial"],required=True)
            cmd.add_argument("--summary",required=True)
        if name=="run":
            for field in ("attempt","work","library"):
                cmd.add_argument("--"+field,required=True)
        if name=="request":
            cmd.add_argument("--expect",required=True,type=int)
            cmd.add_argument("--input",required=True)
    a=parser.parse_args()
    env=os.environ
    ctx=Path(env["SWG_PULL_BOARD"]).resolve(strict=True),env["SWG_PULL_ACTOR"],Path(env["SWG_PULL_KEY_FILE"])
    if a.action=="request":
        return q.request(ctx,a.case,a.expect,a.input)
    if a.action=="assign":
        return q.assign(ctx,a.case,a.expected)
    if a.action=="run":
        import fresh_operator
        return fresh_operator.run(ctx,a.case,a.attempt,a.work,a.library)
    if a.action=="collect":
        return q.collect(ctx,a.case,a.expected,a.outcome,a.summary)
    if a.action=="scout826":
        from fresh826 import scout826
        return scout826(ctx,a.case,a.expected)
    if a.action=="corrected":
        return q.corrected(ctx,a.case,a.expected)
    if a.action=="status":
        return q.status(ctx,a.case)


if __name__=="__main__":
    try:
        print(json.dumps(main(),allow_nan=False))
    except Exception as exc:
        import traceback
        frame=next(f for f in reversed(traceback.extract_tb(exc.__traceback__)) if f.name!="require")
        code=Path(frame.filename).name+":"+str(frame.lineno)
        detail=str(exc) if type(exc) is ValueError and frame.filename.endswith(("fresh_queue.py","fresh826.py")) else type(exc).__name__
        if type(exc) is ValueError and str(exc) in ("local-udp-denied","local-udp-unavailable"):
            detail=str(exc)+" before acceptance. Use the authorized local operator context with UDP."
        if type(exc) is ValueError and str(exc) in ("different-driver-group","held-driver-resource"):
            detail=str(exc)+" before creation. Keep the current reservation and shared driver."
        sys.exit(f"Stopped at {code} ({detail}). Preserve the original operation.")
