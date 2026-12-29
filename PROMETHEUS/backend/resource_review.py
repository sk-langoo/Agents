"""Execute the trusted local worker containment diagnostics for release evidence."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
from .qa import runtime_fingerprint

ROOT = Path(__file__).resolve().parent.parent
TEST_FILE = ROOT / 'tests' / 'test_supervisor.py'
CHECKS = ('test_parent_terminates_worker_at_deadline', 'test_worker_environment_excludes_credentials',
          'test_cancel_group_kills_reaps_and_prevents_queued_workers', 'test_worker_crash_fails_closed_and_records_evidence',
          'test_oversized_input_rejected_before_start', 'test_supplier_join_expansion_rejected_before_allocation',
          'test_pipeline_rejects_output_expansion_during_construction', 'test_worker_output_file_is_kernel_bounded_before_exit',
          'test_real_worker_reports_effective_file_size_limit', 'test_operation_budget_covers_all_families_and_pipeline',
          'test_worker_enforces_and_reports_actual_operation_budget', 'test_worker_reports_successful_operation_count')


def diagnostic_hash():
    return hashlib.sha256(TEST_FILE.read_bytes()).hexdigest()


def run_diagnostics():
    """Run real supervisor tests in a separate, credential-free trusted process."""
    command = [sys.executable, '-m', 'pytest', '-q', *[str(TEST_FILE)+'::'+name for name in CHECKS]]
    started = time.time()
    try:
        result = subprocess.run(command, cwd=ROOT, env={'PATH':os.defpath, 'LANG':'C.UTF-8',
                                 'PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1'}, capture_output=True, text=True, timeout=45)
        passed = (result.returncode == 0 and f'{len(CHECKS)} passed' in result.stdout and ' skipped' not in result.stdout)
        detail = (result.stdout + result.stderr)[-4000:]
    except (OSError, subprocess.TimeoutExpired) as exc:
        passed = False
        detail = str(exc)[:1000]
    return {'passed':passed, 'checks':list(CHECKS), 'diagnostic_hash':diagnostic_hash(),
            'runtime_hash':runtime_fingerprint(), 'executed_at':started, 'detail':detail,
            'limitations':['Local restricted worker has no operating-system filesystem or network isolation',
                           'Operation units are interpreter work units, not CPU instructions']}
