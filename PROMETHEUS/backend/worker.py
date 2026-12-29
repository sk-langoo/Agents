"""Trusted subprocess entry point for the closed application interpreter.

This is not an OS sandbox: the worker has the operating-system privileges of
its caller. Only the data-only DSL is accepted; never execute submitted code.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main():
    budget = None
    try:
        raw = sys.stdin.buffer.read(2_100_001)
        if len(raw) > 2_100_000:
            raise ValueError('Worker request exceeds size limit')
        request = json.loads(raw)
        if not isinstance(request, dict) or set(request) != {'program', 'data'}:
            raise ValueError('Invalid worker request')
        from backend.runtime import execute
        from backend.limits import operation_budget
        with operation_budget() as budget:
            result = execute(request['program'], request['data'])
        response = {'ok': True, 'result': result}
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        response = {'ok': False, 'error': str(exc)[:1000]}
    except Exception:
        response = {'ok': False, 'error': 'Worker execution failed'}
    response['operation_count'] = budget.count if budget is not None else None
    try:
        import resource
        limit, _ = resource.getrlimit(resource.RLIMIT_FSIZE)
        response['effective_limits'] = {'file_size_bytes': None if limit == resource.RLIM_INFINITY else limit}
    except (ImportError, AttributeError, OSError, ValueError):
        response['effective_limits'] = {'file_size_bytes': None}
    sys.stdout.write(json.dumps(response, allow_nan=False, separators=(',', ':')))
    sys.stdout.flush()


if __name__ == '__main__':
    main()
