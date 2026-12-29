import asyncio,sys,types
import pytest
import backend.main as main
from backend.budget import BudgetError

def configure(monkeypatch):
    monkeypatch.setenv('PROMETHEUS_PRICE_MODEL','fake-model')
    monkeypatch.setenv('PROMETHEUS_INPUT_USD_PER_MILLION','1')
    monkeypatch.setenv('PROMETHEUS_OUTPUT_USD_PER_MILLION','2')
    monkeypatch.setenv('OPENAI_API_KEY','synthetic-test-key')

def test_provider_call_reserved_and_settled(monkeypatch):
    configure(monkeypatch);calls=[]
    class Responses:
        async def create(self,**kwargs):
            calls.append(kwargs)
            assert main.budget().summary('run')['calls']==1
            return types.SimpleNamespace(output_text='{"ok":true}',usage=types.SimpleNamespace(input_tokens=10,output_tokens=5))
    class Client:
        def __init__(self,**kwargs): assert kwargs['max_retries']==0;self.responses=Responses()
    monkeypatch.setitem(sys.modules,'openai',types.SimpleNamespace(AsyncOpenAI=Client))
    result,usage=asyncio.run(main.openai_call('run','instruction',{'a':1},'fake-model'))
    assert result=={'ok':True} and len(calls)==1 and usage['budget']['input_tokens']==10

def test_provider_unknown_price_never_sends(monkeypatch):
    configure(monkeypatch);called=[]
    class Client:
        def __init__(self,**kwargs):called.append(True)
    monkeypatch.setitem(sys.modules,'openai',types.SimpleNamespace(AsyncOpenAI=Client))
    with pytest.raises(BudgetError):asyncio.run(main.openai_call('run','instruction',{},'unknown'))
    assert not called

def test_failed_provider_request_remains_uncertain(monkeypatch):
    configure(monkeypatch)
    class Responses:
        async def create(self,**kwargs):raise RuntimeError('network failure')
    class Client:
        def __init__(self,**kwargs):self.responses=Responses()
    monkeypatch.setitem(sys.modules,'openai',types.SimpleNamespace(AsyncOpenAI=Client))
    with pytest.raises(RuntimeError):asyncio.run(main.openai_call('run','instruction',{},'fake-model'))
    assert main.budget().summary('run')['uncertain_calls']==1
