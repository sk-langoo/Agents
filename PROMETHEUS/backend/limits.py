"""Shared execution budget for all operations in one interpreted invocation."""
from contextlib import contextmanager
from contextvars import ContextVar

MAX_OPERATIONS = 1_000_000
_active = ContextVar('interpreter_operation_budget', default=None)

class OperationBudget:
    def __init__(self, limit):
        self.limit = limit
        self.count = 0

    def consume(self, count=1):
        self.count += count
        if self.count > self.limit:
            raise ValueError('Operation limit exceeded')

@contextmanager
def operation_budget(limit=MAX_OPERATIONS):
    budget = OperationBudget(limit)
    token = _active.set(budget)
    try:
        yield budget
    finally:
        _active.reset(token)

def active_budget():
    return _active.get()

def consume(count=1):
    budget = _active.get()
    if budget is None:
        raise RuntimeError('Interpreter operation budget is not active')
    budget.consume(count)
