from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import pytest
from backend.budget import BudgetManager,BudgetError

@pytest.fixture
def manager(tmp_path,monkeypatch):
    monkeypatch.setenv('PROMETHEUS_PRICE_MODEL','test-model')
    monkeypatch.setenv('PROMETHEUS_INPUT_USD_PER_MILLION','10')
    monkeypatch.setenv('PROMETHEUS_OUTPUT_USD_PER_MILLION','20')
    return BudgetManager(tmp_path/'budget.db','session')

def test_reserve_and_reconcile(manager):
    r=manager.reserve('run','test-model',100,100); assert Decimal(manager.summary('run')['reserved_usd'])>0
    manager.settle(r,50,50); s=manager.summary('run');assert Decimal(s['estimated_used_usd'])==Decimal('0.0015') and Decimal(s['reserved_usd'])==0

def test_unknown_pricing_and_excess(manager):
    with pytest.raises(BudgetError):manager.reserve('run','unknown',10,10)
    with pytest.raises(BudgetError):manager.reserve('run','test-model',1000000,1000000)

def test_atomic_parallel_reservation(manager,monkeypatch):
    monkeypatch.setenv('MAX_RUN_COST_USD','0.004')
    def attempt(_):
        try: return manager.reserve('run','test-model',100,100)
        except BudgetError:return None
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(attempt,range(2)))
    assert sum(x is not None for x in results)==1

def test_uncertain_failure_remains_charged_across_restart(manager):
    r=manager.reserve('run','test-model',100,100);manager.settle(r)
    other=BudgetManager(manager.db_path,'next-session');s=other.summary('run');assert s['uncertain_calls']==1 and Decimal(s['estimated_used_usd'])>0

def test_retry_requires_another_reservation(manager,monkeypatch):
    monkeypatch.setenv('MAX_LLM_CALLS_PER_RUN','1');r=manager.reserve('run','test-model',10,10);manager.settle(r)
    with pytest.raises(BudgetError):manager.reserve('run','test-model',10,10)

def test_session_and_daily_budget(manager,monkeypatch):
    monkeypatch.setenv('MAX_SESSION_COST_USD','0.004');monkeypatch.setenv('MAX_DAILY_COST_USD','0.004')
    manager.reserve('one','test-model',100,100)
    with pytest.raises(BudgetError):manager.reserve('two','test-model',100,100)
    other=BudgetManager(manager.db_path,'other')
    with pytest.raises(BudgetError):other.reserve('three','test-model',100,100)

def test_token_limits(manager,monkeypatch):
    monkeypatch.setenv('MAX_RUN_INPUT_TOKENS','99')
    with pytest.raises(BudgetError):manager.reserve('run','test-model',100,1)

def test_no_double_settlement(manager):
    r=manager.reserve('run','test-model',10,10);manager.settle(r,1,1)
    with pytest.raises(BudgetError):manager.settle(r,1,1)
