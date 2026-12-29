"""Persistent conservative request admission. Monetary values are USD as Decimal strings."""
import os, sqlite3, time, uuid
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from dataclasses import dataclass

class BudgetError(ValueError): pass

def dec(value):
    try:
        result=Decimal(str(value))
        if not result.is_finite() or result < 0: raise ValueError()
        return result
    except (InvalidOperation,ValueError): raise BudgetError('Budget and price values must be finite and nonnegative')

def envnum(name, default): return dec(os.getenv(name,default))

@dataclass(frozen=True)
class Pricing:
    input_per_million: Decimal
    output_per_million: Decimal
    source: str
    verified_date: str

class BudgetManager:
    def __init__(self, db_path, session_id=None):
        self.db_path=str(db_path); self.session_id=session_id or uuid.uuid4().hex
        with self.connect() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS inference_ledger (
              id TEXT PRIMARY KEY, run_id TEXT NOT NULL, session_id TEXT NOT NULL, created REAL NOT NULL,
              model TEXT NOT NULL, reserved TEXT NOT NULL, charged TEXT NOT NULL, status TEXT NOT NULL,
              max_input INTEGER NOT NULL, max_output INTEGER NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
              pricing TEXT NOT NULL)''')
    def connect(self):
        c=sqlite3.connect(self.db_path,timeout=10,isolation_level=None); c.row_factory=sqlite3.Row; return c
    def pricing(self, model):
        # Explicitly supplied conservative rates are required. No guessed prices.
        configured=os.getenv('PROMETHEUS_PRICE_MODEL','')
        if not model or configured != model: raise BudgetError('Live execution unavailable because a conservative inference cost estimate cannot be established for the configured model.')
        try:
            inp=dec(os.environ['PROMETHEUS_INPUT_USD_PER_MILLION']); out=dec(os.environ['PROMETHEUS_OUTPUT_USD_PER_MILLION'])
            if inp<=0 or out<=0: raise BudgetError('Configured prices must be positive')
            return Pricing(inp,out,os.getenv('PROMETHEUS_PRICE_SOURCE','user-configured conservative estimate'),os.getenv('PROMETHEUS_PRICE_DATE','unverified'))
        except KeyError: raise BudgetError('Live execution unavailable because a conservative inference cost estimate cannot be established for the configured model.')
    def reserve(self,run_id,model,max_input,max_output):
        p=self.pricing(model)
        if type(max_input) is not int or type(max_output) is not int or max_input<0 or max_output<=0: raise BudgetError('Invalid token reservation')
        margin=envnum('BUDGET_SAFETY_MARGIN_PERCENT','20')
        cost=((p.input_per_million*max_input+p.output_per_million*max_output)/Decimal(1_000_000))*(1+margin/100)
        limits={'run':envnum('MAX_RUN_COST_USD','0.25'),'session':envnum('MAX_SESSION_COST_USD','2'),'daily':envnum('MAX_DAILY_COST_USD','5')}
        c=self.connect()
        try:
            c.execute('BEGIN IMMEDIATE')
            rows=c.execute('SELECT * FROM inference_ledger').fetchall(); now=time.time(); day=int(now//86400)
            def exposure(r): return dec(r['reserved']) if r['status'] in ('reserved','uncertain') else dec(r['charged'])
            groups={'run':[r for r in rows if r['run_id']==run_id], 'session':[r for r in rows if r['session_id']==self.session_id], 'daily':[r for r in rows if int(r['created']//86400)==day]}
            for name,items in groups.items():
                if sum((exposure(r) for r in items),Decimal(0))+cost>limits[name]: raise BudgetError(f'{name} budget exhausted')
            run=groups['run']
            if len(run)>=int(envnum('MAX_LLM_CALLS_PER_RUN','25')): raise BudgetError('request count budget exhausted')
            if sum(r['max_input'] if r['status'] in ('reserved','uncertain') else (r['input_tokens'] or 0) for r in run)+max_input>int(envnum('MAX_RUN_INPUT_TOKENS','100000')): raise BudgetError('input token budget exhausted')
            if sum(r['max_output'] if r['status'] in ('reserved','uncertain') else (r['output_tokens'] or 0) for r in run)+max_output>int(envnum('MAX_RUN_OUTPUT_TOKENS','30000')): raise BudgetError('output token budget exhausted')
            ident=uuid.uuid4().hex
            import json
            price=json.dumps({'input':str(p.input_per_million),'output':str(p.output_per_million),'source':p.source,'date':p.verified_date})
            c.execute('INSERT INTO inference_ledger VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(ident,run_id,self.session_id,now,model,str(cost),'0','reserved',max_input,max_output,None,None,price));c.execute('COMMIT');return ident
        except BaseException:
            c.execute('ROLLBACK');raise
        finally:c.close()
    def settle(self,ident,input_tokens=None,output_tokens=None):
        import json
        c=self.connect()
        try:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM inference_ledger WHERE id=?',(ident,)).fetchone()
            if not r or r['status']!='reserved': raise BudgetError('Reservation already settled or missing')
            valid=(type(input_tokens) is int and type(output_tokens) is int and 0<=input_tokens<=r['max_input'] and 0<=output_tokens<=r['max_output'])
            if valid:
                p=json.loads(r['pricing']); actual=(dec(p['input'])*input_tokens+dec(p['output'])*output_tokens)/Decimal(1_000_000)
                c.execute('UPDATE inference_ledger SET status=?,charged=?,input_tokens=?,output_tokens=? WHERE id=?',('settled',str(actual),input_tokens,output_tokens,ident))
            else: c.execute("UPDATE inference_ledger SET status='uncertain',charged=reserved WHERE id=?",(ident,))
            c.execute('COMMIT')
        except BaseException:
            c.execute('ROLLBACK');raise
        finally:c.close()
    def summary(self,run_id):
        with self.connect() as c: rows=c.execute('SELECT * FROM inference_ledger WHERE run_id=?',(run_id,)).fetchall()
        charged=sum((dec(r['charged']) for r in rows if r['status']!='reserved'),Decimal(0)); reserved=sum((dec(r['reserved']) for r in rows if r['status']=='reserved'),Decimal(0)); limit=envnum('MAX_RUN_COST_USD','0.25')
        return {'limit_usd':str(limit),'estimated_used_usd':str(charged),'reserved_usd':str(reserved),'remaining_usd':str(max(Decimal(0),limit-charged-reserved)),'calls':len(rows),'input_tokens':sum(r['input_tokens'] or 0 for r in rows),'output_tokens':sum(r['output_tokens'] or 0 for r in rows),'uncertain_calls':sum(r['status']=='uncertain' for r in rows)}
