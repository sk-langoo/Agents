"""Run a data-only exported definition with the trusted local runtime."""
import json,sys
from pathlib import Path
from .supervisor import execute

def load_bounded(path,limit):
    p=Path(path)
    with p.open('rb') as f:data=f.read(limit+1)
    if len(data)>limit:raise ValueError('File exceeds allowed size')
    return json.loads(data)

def main():
    if len(sys.argv)!=3:
        print('Usage: python -m backend.cli application.json sample-inputs.json',file=sys.stderr);return 2
    try:
        program=load_bounded(sys.argv[1],50_000);data=load_bounded(sys.argv[2],2_000_000)
        print(json.dumps(execute(program,data),indent=2));return 0
    except (ValueError,OSError,TypeError) as e:
        print(f'Execution failed: {e}',file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
