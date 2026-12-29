"""Supervise the closed data interpreter; this is not an OS sandbox."""
import contextvars
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import uuid

from .runtime import MAX_BYTES, MAX_ROWS, MAX_JOIN_ITERATIONS, MAX_AGGREGATE_SUPPLIER_TEXT, validate_program
from .limits import MAX_OPERATIONS

WORKER = Path(__file__).with_name('worker.py').resolve()
MAX_REQUEST = 2_100_000
MAX_RESPONSE = 5_100_000
WALL_SECONDS = 12
_slots = threading.BoundedSemaphore(2)
_lock = threading.RLock()
_groups = {}
_current_group = contextvars.ContextVar('prometheus_execution_group', default=None)

# A fixed trusted bootstrap installs the file-size limit before importing the
# worker. No application-provided code is evaluated or inserted into it.
_BOOTSTRAP = '''import runpy,sys
try:
    import resource
except ImportError:
    resource = None
if resource is not None and hasattr(resource, "RLIMIT_FSIZE"):
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    limit = int(sys.argv[2])
    if hard != resource.RLIM_INFINITY:
        limit = min(limit, hard)
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, hard))
runpy.run_path(sys.argv[1], run_name="__main__")
'''

def _file_limit():
    try:
        import resource
        if not hasattr(resource, 'RLIMIT_FSIZE'):
            return None
        _, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        return MAX_RESPONSE if hard == resource.RLIM_INFINITY else min(MAX_RESPONSE, hard)
    except (ImportError, OSError, ValueError):
        return None

class _Group:
    def __init__(self):
        self.cancelled = threading.Event()
        self.processes = set()
        self.evidence = []

@contextmanager
def execution_group(group_id):
    """Associate worker executions, including asyncio.to_thread calls, with a run."""
    with _lock:
        group = _Group()
        _groups[group_id] = group
    token = _current_group.set(group)
    try:
        yield
    finally:
        _current_group.reset(token)

def cancel_group(group_id):
    """Prevent queued work, terminate running workers and wait for them to exit."""
    with _lock:
        group = _groups.get(group_id)
        if group is None:
            return {'found': False, 'terminated': 0, 'reaped': True}
        group.cancelled.set()
        processes = list(group.processes)
        terminated = 0
        for process in processes:
            if process.poll() is None:
                try:
                    process.kill()
                    terminated += 1
                except ProcessLookupError:
                    pass
    reaped = True
    for process in processes:
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            reaped = False
    return {'found': True, 'terminated': terminated, 'reaped': reaped}

def group_evidence(group_id):
    with _lock:
        group = _groups.get(group_id)
        return list(group.evidence) if group else []

def forget_group(group_id):
    with _lock:
        _groups.pop(group_id, None)

def _runtime_hash():
    digest = hashlib.sha256()
    for name in ('runtime.py', 'operations.py', 'expressions.py', 'limits.py', 'worker.py', 'supervisor.py'):
        path = Path(__file__).with_name(name)
        digest.update(name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()

def execute(program, data):
    validate_program(program)
    if not isinstance(data, dict):
        raise ValueError('Input must be an object')
    try:
        data_bytes = json.dumps(data, allow_nan=False).encode('utf-8')
        program_bytes = json.dumps(program, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
        request = json.dumps({'program': program, 'data': data}, allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError('Input must be finite JSON') from exc
    if len(data_bytes) > MAX_BYTES:
        raise ValueError('Input exceeds 2 MB')
    if len(request) > MAX_REQUEST:
        raise ValueError('Worker request exceeds size limit')
    group = _current_group.get()
    start = time.monotonic()
    file_limit = _file_limit()
    evidence = {'execution_id': uuid.uuid4().hex, 'application_hash': hashlib.sha256(program_bytes).hexdigest(),
                'runtime_hash': _runtime_hash(), 'isolation_profile': 'restricted_local_worker',
                'configured_limits': {'input_bytes': MAX_BYTES, 'request_bytes': MAX_REQUEST,
                                      'response_bytes': MAX_RESPONSE, 'wall_seconds': WALL_SECONDS, 'concurrent_workers': 2,
                                      'rows_per_input': MAX_ROWS, 'join_iterations': MAX_JOIN_ITERATIONS,
                                      'supplier_text_bytes': MAX_AGGREGATE_SUPPLIER_TEXT,
                                      'expression_nodes': 150, 'expression_depth': 12, 'operations': MAX_OPERATIONS},
                'effective_limits': {'input_bytes': MAX_BYTES, 'request_bytes': MAX_REQUEST,
                                     'worker_file_size_bytes': None,
                                     'worker_file_size_expected_bytes': file_limit,
                                     'response_bytes_checked_after_worker_exit': MAX_RESPONSE,
                                     'wall_seconds': WALL_SECONDS, 'concurrent_workers': 2,
                                     'rows_per_input': MAX_ROWS, 'join_iterations': MAX_JOIN_ITERATIONS,
                                     'supplier_text_bytes': MAX_AGGREGATE_SUPPLIER_TEXT,
                                     'expression_nodes': 150, 'expression_depth': 12, 'operations': MAX_OPERATIONS,
                                     'os_network_isolation': False, 'os_filesystem_isolation': False},
                'input_bytes': len(data_bytes), 'output_bytes': None, 'operation_count': None,
                'exit_status': None, 'termination_reason': None}
    acquired = False
    process = None
    try:
        while not acquired:
            if group and group.cancelled.is_set():
                evidence['termination_reason'] = 'cancelled_while_queued'
                raise ValueError('Worker execution cancelled')
            acquired = _slots.acquire(timeout=.05)
        if group and group.cancelled.is_set():
            evidence['termination_reason'] = 'cancelled_while_queued'
            raise ValueError('Worker execution cancelled')
        environment = {'PATH': os.defpath, 'LANG': 'C.UTF-8'}
        with tempfile.TemporaryDirectory(prefix='prometheus-worker-') as cwd:
            with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
                with _lock:
                    if group and group.cancelled.is_set():
                        evidence['termination_reason'] = 'cancelled_while_queued'
                        raise ValueError('Worker execution cancelled')
                    process = subprocess.Popen(
                        [sys.executable, '-I', '-c', _BOOTSTRAP, str(WORKER), str(MAX_RESPONSE)], stdin=subprocess.PIPE,
                        stdout=output, stderr=errors, cwd=cwd, env=environment,
                        close_fds=True, start_new_session=True,
                    )
                    if group:
                        group.processes.add(process)
                try:
                    process.communicate(request, timeout=WALL_SECONDS)
                except subprocess.TimeoutExpired as exc:
                    process.kill()
                    process.communicate()
                    evidence['termination_reason'] = 'wall_clock_limit'
                    raise ValueError('Worker wall-clock time limit exceeded') from exc
                except BaseException:
                    process.kill()
                    process.communicate()
                    raise
                finally:
                    evidence['exit_status'] = process.returncode
                    if group:
                        with _lock:
                            group.processes.discard(process)
                evidence['output_bytes'] = output.tell()
                if group and group.cancelled.is_set():
                    evidence['termination_reason'] = 'cancelled'
                    raise ValueError('Worker execution cancelled')
                if process.returncode != 0:
                    evidence['termination_reason'] = 'worker_failed'
                    raise ValueError('Worker process failed')
                if output.tell() > MAX_RESPONSE:
                    evidence['termination_reason'] = 'response_limit'
                    raise ValueError('Worker output exceeds size limit')
                output.seek(0)
                try:
                    response = json.load(output)
                except (ValueError, UnicodeDecodeError) as exc:
                    evidence['termination_reason'] = 'invalid_response'
                    raise ValueError('Worker returned invalid JSON') from exc
                if not isinstance(response, dict) or not isinstance(response.get('ok'), bool):
                    raise ValueError('Worker returned invalid response')
                if type(response.get('operation_count')) is int:
                    evidence['operation_count'] = response['operation_count']
                limits = response.get('effective_limits', {})
                if isinstance(limits, dict) and type(limits.get('file_size_bytes')) is int:
                    evidence['effective_limits']['worker_file_size_bytes'] = limits['file_size_bytes']
                if not response['ok']:
                    evidence['termination_reason'] = 'input_or_policy_rejected'
                    raise ValueError(str(response.get('error', 'Worker execution failed'))[:1000])
                if not isinstance(response.get('result'), dict):
                    raise ValueError('Worker returned invalid result')
                evidence['termination_reason'] = 'completed'
                return response['result']
    finally:
        if acquired:
            _slots.release()
        evidence['duration_ms'] = round((time.monotonic() - start) * 1000, 2)
        if evidence['termination_reason'] is None:
            evidence['termination_reason'] = 'supervisor_error'
        if group:
            with _lock:
                if len(group.evidence) < 1000:
                    group.evidence.append(evidence)
