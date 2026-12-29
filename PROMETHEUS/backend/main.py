import asyncio, json, os, sqlite3, time, uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from .runtime import validate_program
from .supervisor import execute
from . import supervisor
from .fixtures import SUPPLIER, CAPACITY, PROGRAMS, sample, qa_fixture
from .qa import validate_suite, run_suite, review_suite, digest
from .mutation import run_mutations
from .gates import gate_report
from .budget import BudgetManager, BudgetError
from .versions import init_versions, append_version, load_versions
from .exports import make_export
from .contracts import manifest,validate_schemas
from .baseline import run_baseline
from .requirements import catalog
from .design_review import design_bundle
from .security_review import review as security_review
from .browser_validation import validate_browser, _fixture as demo_sample
from .release import init_releases, issue_certificate, certificate_current, latest_certificate, ReleaseError
from .resource_review import run_diagnostics
from .problem_review import replay_semantic_review
from .portfolio import init_portfolio, create as create_opportunity_record, assign as assign_opportunity, metrics as portfolio_metrics

ROOT=Path(__file__).resolve().parent.parent
load_dotenv(ROOT/'.env')
DB=Path(os.getenv('PROMETHEUS_DATABASE', str(ROOT/'data'/'prometheus.sqlite3'))).expanduser()
SESSION_ID=uuid.uuid4().hex
TASKS={}
def budget(): return BudgetManager(DB, SESSION_ID)
AGENTS=['Customer Discovery','Business Value','Product Strategy','Technical Architecture','Design Review','Software Engineering','Quality Assurance','Security and Governance','Release Manager']
UNSUPPORTED=['machinery','plc','industrial control','safety-critical','financial transaction','surveillance','credentials','secret','system of record','production deployment']

def db():
    c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row; return c

def init():
    DB.parent.mkdir(exist_ok=True)
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, problem TEXT NOT NULL, mode TEXT NOT NULL, kind TEXT, status TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, program TEXT, tests TEXT, usage TEXT, error TEXT); CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, ts REAL NOT NULL, agent TEXT NOT NULL, message TEXT NOT NULL, artifact TEXT);''')
        init_versions(c)
        init_portfolio(c)
        init_releases(c)
        c.execute('CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, run_id TEXT NOT NULL, request_hash TEXT NOT NULL)')
        c.execute("UPDATE runs SET status='INTERRUPTED',error='Server restarted during execution',updated=? WHERE status='RUNNING'",(time.time(),))

def archive_replays():
    with db() as c:
        return c.execute("UPDATE runs SET status='ARCHIVED' WHERE mode='replay' AND status NOT IN ('RUNNING','ARCHIVED')").rowcount

def row(id):
    with db() as c: r=c.execute('SELECT * FROM runs WHERE id=?',(id,)).fetchone()
    if not r: raise HTTPException(404,'Run not found')
    d=dict(r)
    for k in ('program','tests','usage'):
        if d[k]: d[k]=json.loads(d[k])
    return d

def update(id,**kw):
    kw['updated']=time.time()
    with db() as c: c.execute('UPDATE runs SET '+','.join(k+'=?' for k in kw)+' WHERE id=?',(*[json.dumps(v) if isinstance(v,(dict,list)) else v for v in kw.values()],id))

def event(id,agent,message,artifact=None):
    with db() as c: c.execute('INSERT INTO events(run_id,ts,agent,message,artifact) VALUES(?,?,?,?,?)',(id,time.time(),agent,message,json.dumps(artifact) if artifact is not None else None))

def events(id):
    with db() as c: rows=c.execute('SELECT * FROM events WHERE run_id=? ORDER BY id',(id,)).fetchall()
    return [{**dict(r),'artifact':json.loads(r['artifact']) if r['artifact'] else None} for r in rows]

def business(hours=6,weeks=50,rate=75,coverage=.8,count=1):
    vals=[hours,weeks,rate,coverage,count]
    if any(not isinstance(x,(int,float)) or isinstance(x,bool) or x<0 or x>1000000 for x in vals) or coverage>1: raise ValueError('Invalid assumptions')
    annual=hours*weeks*count
    return {'assumptions':{'hours_per_week':hours,'weeks':weeks,'hourly_cost':rate,'coverage':coverage,'workflows':count},'annual_manual_hours':annual,'recovered_hours':annual*coverage,'remaining_hours':annual*(1-coverage),'current_capacity_cost':annual*rate,'gross_capacity_value':annual*coverage*rate,'scenarios':{str(int(c*100))+'%':annual*c*rate for c in (.6,.8,.95)},'portfolio':{str(n):hours*weeks*rate*coverage*n for n in (5,20,50)},'caveat':'Recovered capacity is not cash savings. Portfolio assumes independent equivalent workflows and excludes overlap, costs and adoption variability.'}

def tests(program):
    kind=program['rules']['base']['kind'] if program.get('kind')=='pipeline' else program.get('kind')
    return run_baseline(kind,program)

class NewRun(BaseModel):
    problem: str=Field(min_length=10,max_length=4000)
    mode: Literal['replay','live']='replay'
    idempotency_key: str | None=Field(default=None,max_length=128)
class OpportunityInput(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    annual_value:float=Field(ge=0,le=1_000_000_000)
    benefit_group:str=Field(default='',max_length=120)
    overlap:float=Field(default=0,ge=0,le=1)
class Assignment(BaseModel): opportunity_id:str=Field(min_length=1,max_length=64)
class AppInput(BaseModel): data: dict[str,Any]
class Assumptions(BaseModel):
    hours: float=6; weeks: float=50; rate: float=75; coverage: float=.8; count: float=1
class AgentOutput(BaseModel):
    summary: str
    observations: list[str]
    assumptions: list[str]
    recommendations: list[str]

async def openai_call(run_id, instructions, payload, model):
    from openai import AsyncOpenAI
    serialized=json.dumps(payload,ensure_ascii=True)
    # UTF-8 bytes plus fixed framing overhead conservatively bound common text tokenization.
    max_input=len(instructions.encode())+len(serialized.encode())+1024
    max_output=int(os.getenv('MAX_AGENT_OUTPUT_TOKENS','1800'))
    manager=budget(); reservation=manager.reserve(run_id,model,max_input,max_output)
    try:
        client=AsyncOpenAI(api_key=os.getenv('OPENAI_API_KEY'),timeout=45,max_retries=0)
        response=await client.responses.create(model=model,instructions=instructions,input=serialized,max_output_tokens=max_output,text={'format':{'type':'json_object'}})
        usage=response.usage
        manager.settle(reservation,usage.input_tokens if usage else None,usage.output_tokens if usage else None)
    except BaseException:
        try: manager.settle(reservation)
        except BudgetError: pass
        raise
    data=json.loads(response.output_text)
    return data, {'model':model,'input_tokens':usage.input_tokens if usage else None,'output_tokens':usage.output_tokens if usage else None,'budget':manager.summary(run_id)}

async def run_workflow(id):
    r=row(id); problem=r['problem']; mode=r['mode']; started=time.monotonic()
    try:
        if any(w in problem.lower() for w in UNSUPPORTED):
            event(id,'Orchestrator','Request falls outside the supported prototype boundary. Refer to a human-led engineering review.'); update(id,status='DEFERRED'); return
        text=problem.lower()
        kind='inventory' if any(x in text for x in ('inventory','stock shortage')) else 'quality' if any(x in text for x in ('inspection','quality','defect')) else 'purchase_order' if any(x in text for x in ('purchase order','purchase orders','procurement')) else 'capacity' if any(x in text for x in ('capacity','work center','work centre')) else 'supplier_reconciliation' if any(x in text for x in ('supplier','commitment','delivery','reconcil')) else None
        if not kind:
            event(id,'Orchestrator','This request does not match a supported operation. Refer it to human discovery.'); update(id,status='DEFERRED'); return
        update(id,kind=kind); event(id,'Orchestrator',f'Qualified as {kind.replace("_"," ")}. '+('Precomputed demonstration artifacts; no AI calls.' if mode=='replay' else 'Live AI mode.'))
        if mode=='live' and (not os.getenv('OPENAI_API_KEY') or not os.getenv('OPENAI_MODEL_FAST') or not os.getenv('OPENAI_MODEL_CODE')): raise ValueError('Live mode requires OPENAI_API_KEY, OPENAI_MODEL_FAST and OPENAI_MODEL_CODE in .env. Replay remains available.')
        usage=[]; program=PROGRAMS[kind]
        diagnostic=mode=='replay' and kind=='capacity' and 'repair diagnostic' in problem.lower()
        if diagnostic: program={'kind':'capacity','rules':{**CAPACITY['rules'],'overload_threshold':1.5}}
        replay={
          'Customer Discovery':{'summary':'Identify operational exceptions that threaten production and require intervention.','observations':['Inputs are fictional, local datasets.','Users need explainable priorities.'],'assumptions':['Process ownership and adoption need confirmation.'],'recommendations':['Validate source data with a process owner.']},
          'Business Value':business(),
          'Product Strategy':{'alternatives':['Standard spreadsheet: low effort, limited controls','Standalone local application: explainable and contained','Enterprise integration: higher reach, cost and governance'],'recommendation':'Standalone prototype; defer integration and autonomous actions.'},
          'Technical Architecture':{'category':kind,'design':'Structured data, constrained program definition and reusable renderer. No system-of-record writes.'},
          'Design Review':{'findings':['Validate allocation semantics and duplicate identifiers.','Human approval is needed for production.'],'decision':'Proceed to independent tests.'},
          'Software Engineering':program,
          'Quality Assurance':{'scope':'Execute independent deterministic policy and functional checks.'},
          'Security and Governance':{'scope':'Closed operation allowlist; generated definitions have no network or filesystem operations. The worker itself is not OS-isolated.'},
          'Release Manager':{'recommendation':'Human review required. Mandatory release gates are incomplete; no launch or production deployment.'}}
        context={'problem':problem,'category':kind,'enterprise_context':'ACME Manufacturing is a fictional diversified industrial manufacturer. No enterprise system integration is available.'}
        requirement_catalog=catalog(kind)
        event(id,'Orchestrator','Recorded curated baseline requirements',requirement_catalog)
        context['baseline_requirements']=requirement_catalog
        design=design_bundle(problem,kind,PROGRAMS[kind])
        event(id,'Design Review','Reviewed prototype requirements and architecture',design)
        problem_review=replay_semantic_review(problem,kind,mode=mode,source='fixture',requirement_ids=[r['id'] for r in design['requirements']['functional_requirements']])
        event(id,'Design Review','Problem-specific replay scope review',problem_review)
        context['approved_requirements']=design['requirements']
        context['approved_architecture']=design['architecture']
        frozen_suite=None
        for agent in AGENTS:
            if row(id)['status']=='CANCELLED': return
            t=time.monotonic(); event(id,agent,'Started')
            artifact=replay[agent]
            if agent=='Software Engineering':
                frozen_suite=qa_fixture(kind)
                required_ids=[r['id'] for r in requirement_catalog['requirements']]
                if mode=='live':
                    qa_prompt='You are an independent QA engineer. Derive structured tests from the requirements and examples. Return only a JSON object with requirements and cases in the exact supplied schema. Preserve all requirement IDs, cover every requirement, and do not use code or executable expressions. Inputs and assertions must be valid for the provided runtime schema. Do not assume the engineering implementation.'
                    frozen_suite,u=await openai_call(id,qa_prompt,{'problem':problem,'category':kind,'approved_requirements':design['requirements'],'approved_architecture':design['architecture'],'requirements_and_schema_example':frozen_suite},os.getenv('OPENAI_MODEL_FAST'))
                    usage.append(u)
                validate_suite(frozen_suite,required_ids,kind)
                qa_review=review_suite(frozen_suite,kind,required_ids,design['requirements_approval']['requirements_hash'],design['architecture_approval']['architecture_hash'])
                event(id,'Quality Assurance','Independent test design review',qa_review)
                if not qa_review['approved']: raise ValueError('Test design failed review: '+str(qa_review['findings']))
                event(id,'Quality Assurance','Frozen test design before engineering',frozen_suite)
            if mode=='live' and agent not in ('Business Value','Quality Assurance','Security and Governance','Release Manager'):
                if agent=='Software Engineering':
                    prompt='You are a software engineering agent. Return ONLY a JSON pipeline definition with kind pipeline and rules containing base and outputs. Base must match the supplied base program. Outputs is a nonempty map from field names to expression trees. Generate meaningful business-specific computed outputs using existing result fields. Expressions are one-key objects: field, literal, or add/subtract/multiply/divide/greater/less/equal/and/or/concat with two expressions, or if with three expressions. No other operations, code, imports or network. Keep mandatory fields compatible with the requirements.'
                    data,u=await openai_call(id,prompt,{**context,'base_program':program,'pipeline_example':{'kind':'pipeline','rules':{'base':program,'outputs':{'review_status':{'if':[{'equal':[{'field':'status'},{'literal':'ON_TRACK'}]},{'literal':'Monitor'},{'literal':'Review'}]}}}}},os.getenv('OPENAI_MODEL_CODE')); validate_program(data)
                    if data.get('kind')!='pipeline' or data['rules']['base']!=program: raise ValueError('Engineering must return a pipeline over the approved base operation')
                    program=data; artifact=data
                else:
                    prompt=f'You are the {agent} agent. Return a JSON object with exactly summary (string), observations (array of strings), assumptions (array of strings), recommendations (array of strings). Be specific, distinguish assumptions, and do not claim verification. No integration or production deployment.'
                    data,u=await openai_call(id,prompt,context,os.getenv('OPENAI_MODEL_FAST')); artifact=AgentOutput.model_validate(data).model_dump(); context[agent]=artifact
                usage.append(u)
            if row(id)['status']=='CANCELLED': return
            if agent=='Quality Assurance':
                artifact=await asyncio.to_thread(run_suite,program,frozen_suite)
                baseline_results=await asyncio.to_thread(tests,program)
                initial_baseline={'source_hash':digest(program),'checks':baseline_results}
                with db() as c: version=append_version(c,id,program,frozen_suite,artifact,'initial generation',initial_baseline)
                event(id,'Software Engineering',f'Version {version} evaluated',{'source_hash':digest(program),'suite_hash':digest(frozen_suite)})
                frozen_hash=digest(frozen_suite)
                max_repairs=min(2,max(0,int(os.getenv('MAX_REPAIR_ATTEMPTS','2'))))
                attempts=0
                while (not artifact['passed'] or not all(t['passed'] for t in baseline_results)) and attempts<max_repairs:
                    event(id,'Quality Assurance','Functional tests failed; repair requested',{**artifact,'baseline_tests':baseline_results})
                    attempts+=1
                    if row(id)['status']=='CANCELLED': return
                    if mode=='live':
                        repair_prompt='Repair this restricted JSON application definition using the observed test failures. Return only the corrected program JSON with the exact same schema; do not alter the tests or add operations.'
                        candidate,u=await openai_call(id,repair_prompt,{'problem':problem,'approved_requirements':design['requirements'],'approved_architecture':design['architecture'],'program':program,'failures':artifact,'baseline_failures':[x for x in baseline_results if not x['passed']],'frozen_tests':frozen_suite},os.getenv('OPENAI_MODEL_CODE'))
                        usage.append(u)
                    elif diagnostic and attempts==1:
                        candidate=CAPACITY
                    else:
                        break
                    validate_program(candidate)
                    if mode=='live' and (candidate.get('kind')!='pipeline' or candidate['rules']['base']!=PROGRAMS[kind]): raise ValueError('Repair must retain the approved base operation')
                    if digest(frozen_suite)!=frozen_hash: raise ValueError('Frozen test suite changed during repair')
                    program=candidate
                    baseline_results=await asyncio.to_thread(tests,program)
                    artifact=await asyncio.to_thread(run_suite,program,frozen_suite)
                    with db() as c: version=append_version(c,id,program,frozen_suite,artifact,f'repair attempt {attempts}',{'source_hash':digest(program),'checks':baseline_results})
                    event(id,'Software Engineering',('Replayed precomputed repair' if mode=='replay' else 'Generated repair')+f' attempt {attempts}',{'program':program,'source_hash':digest(program),'baseline_tests':baseline_results,'regression':artifact})
                if not artifact['passed'] or not all(t['passed'] for t in baseline_results):
                    event(id,'Quality Assurance','Functional or baseline tests failed; release blocked',{**artifact,'baseline_tests':baseline_results})
                    raise ValueError('Functional or baseline tests failed; inspect QA evidence')
            if agent=='Security and Governance': validate_program(program)
            if agent=='Release Manager':
                refreshed_design=design_bundle(problem,kind,program)
                if digest(refreshed_design['requirements'])!=digest(design['requirements']) or digest(refreshed_design['architecture'])!=digest(design['architecture']):
                    raise ValueError('Approved build contract changed during engineering')
                design=refreshed_design
                event(id,'Design Review','Reviewed prototype requirements and architecture',design)
                mutation_report=await asyncio.to_thread(run_mutations,kind,program,frozen_suite)
                event(id,'Quality Assurance','Reference defect sensitivity assessment',mutation_report)
                results=await asyncio.to_thread(tests,program)
                if not all(x['passed'] for x in results): raise ValueError('Mandatory validation failed: '+json.dumps(results))
                app_manifest=manifest(id,kind,program,version)
                schema_evidence=await asyncio.to_thread(validate_schemas,kind,program)
                event(id,'Orchestrator','Validated application manifest',app_manifest)
                event(id,'Orchestrator','Validated sample input and output schemas',schema_evidence)
                resource_report=await asyncio.to_thread(run_diagnostics)
                event(id,'Security and Governance','Worker resource diagnostics',resource_report)
                security=security_review(problem,kind,program,app_manifest,version,design['requirements_approval']['requirements_hash'],design['architecture_approval']['architecture_hash'],design,{'baseline':results,'resources':resource_report})
                event(id,'Security and Governance','Independent deterministic security review',security)
                try:
                    interaction=await asyncio.to_thread(validate_browser,program,kind,design['requirements_approval']['requirements_hash'])
                except (ValueError,OSError) as exc:
                    interaction={'passed':False,'error':str(exc)[:500],'candidate_hash':digest(program)}
                event(id,'Quality Assurance','Browser interaction validation',interaction)
                update(id,program=program,tests=results,usage=usage)
            event(id,agent,f'Completed in {time.monotonic()-t:.2f}s',artifact)
            if mode=='replay': await asyncio.sleep(.12)
        event(id,'Orchestrator',f'Validation stages completed in {time.monotonic()-started:.2f}s; evaluating release evidence.')
    except asyncio.CancelledError:
        event(id,'Orchestrator','Cancellation acknowledged; in-flight requests may still be billed.')
        raise
    except BudgetError as e:
        event(id,'Orchestrator','Budget admission stopped the run: '+str(e)); update(id,status='BUDGET_EXHAUSTED',error=str(e))
    except Exception as e:
        event(id,'Orchestrator','Workflow stopped: '+str(e)[:600]); update(id,status='NEEDS_HUMAN_REVIEW',error=str(e)[:600])

@asynccontextmanager
async def lifespan(app): init(); yield
app=FastAPI(title='Prometheus',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['GET','POST'],allow_headers=['Content-Type'])
@app.get('/api/health')
def health(): return {'status':'ok','runtime':'restricted DSL','live_configured':bool(os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_MODEL_FAST') and os.getenv('OPENAI_MODEL_CODE'))}
@app.get('/api/portfolio')
def get_portfolio():
    with db() as c: return portfolio_metrics(c)
@app.post('/api/opportunities')
def add_opportunity(body:OpportunityInput):
    try:
        with db() as c: id=create_opportunity_record(c,**body.model_dump())
        return {'id':id}
    except ValueError as e: raise HTTPException(422,str(e))
@app.post('/api/runs/{id}/opportunity')
def assign_run(id:str,body:Assignment):
    try:
        with db() as c: assign_opportunity(c,body.opportunity_id,id)
        return {'status':'linked'}
    except ValueError as e: raise HTTPException(404,str(e))
@app.get('/api/runs')
def list_runs():
    with db() as c: return [dict(x) for x in c.execute("SELECT id,problem,mode,kind,status,created,updated FROM runs WHERE status!='ARCHIVED' ORDER BY created DESC LIMIT 100")]
async def guarded_workflow(id):
    try:
        with supervisor.execution_group(id):
            try:
                await asyncio.wait_for(run_workflow(id), timeout=float(os.getenv('MAX_WORKFLOW_SECONDS','300')))
            except BaseException:
                await asyncio.to_thread(supervisor.cancel_group,id)
                raise
            finally:
                worker_evidence=supervisor.group_evidence(id)
                if worker_evidence:
                    event(id,'Orchestrator','Supervised worker execution evidence',{'executions':worker_evidence})
            current=row(id)
            if current['status']=='RUNNING':
                ev=events(id)
                certificate=None
                with db() as c:
                    versions=load_versions(c,id)
                    if gate_report(current,ev,versions)['approved']:
                        certificate=issue_certificate(c,current,ev,versions)
                        changed=c.execute("UPDATE runs SET status='APPROVED_FOR_SANDBOX',error=NULL,updated=? WHERE id=? AND status='RUNNING'",(time.time(),id)).rowcount
                        if not changed: raise ReleaseError('Run stopped before release authorization')
                    else:
                        c.execute("UPDATE runs SET status='NEEDS_HUMAN_REVIEW',error=?,updated=? WHERE id=? AND status='RUNNING'",('Mandatory release evidence is incomplete; normal application launch is disabled.',time.time(),id))
                if certificate:
                    event(id,'Release Manager','Issued internal sandbox release certificate',certificate)
    except asyncio.TimeoutError:
        if row(id)['status']=='RUNNING': update(id,status='TIMED_OUT',error='Workflow time limit exceeded')
        event(id,'Orchestrator','Workflow timed out; any in-flight request may have incurred cost.')
    except asyncio.CancelledError:
        pass
    finally:
        supervisor.forget_group(id)
        TASKS.pop(id,None)

@app.post('/api/runs')
async def create_run(body:NewRun):
    import hashlib
    request_hash=hashlib.sha256(json.dumps([body.problem,body.mode]).encode()).hexdigest()
    id=uuid.uuid4().hex
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if body.idempotency_key:
            prior=c.execute('SELECT run_id,request_hash FROM idempotency WHERE key=?',(body.idempotency_key,)).fetchone()
            if prior:
                if prior['request_hash']!=request_hash: raise HTTPException(409,'Idempotency key already used for a different request')
                return {'id':prior['run_id']}
        c.execute('INSERT INTO runs(id,problem,mode,status,created,updated) VALUES(?,?,?,?,?,?)',(id,body.problem,body.mode,'RUNNING',time.time(),time.time()))
        if body.idempotency_key: c.execute('INSERT INTO idempotency VALUES(?,?,?)',(body.idempotency_key,id,request_hash))
    TASKS[id]=asyncio.create_task(guarded_workflow(id)); return {'id':id}
@app.post('/api/runs/{id}/retry')
async def retry(id:str):
    prior=row(id)
    if prior['status'] not in ('INTERRUPTED','FAILED','TIMED_OUT','BUDGET_EXHAUSTED','NEEDS_HUMAN_REVIEW','CANCELLED'):
        raise HTTPException(409,'This run cannot be retried')
    return await create_run(NewRun(problem=prior['problem'],mode=prior['mode']))
@app.get('/api/runs/{id}')
def get_run(id:str):
    r=row(id); ev=events(id)
    with db() as c:
        versions=load_versions(c,id); certificate=latest_certificate(c,id)
    return {**r,'events':ev,'versions':versions,'certificate':certificate,'budget':budget().summary(id),'gates':gate_report(r,ev,versions)}
@app.get('/api/runs/{id}/versions')
def get_versions(id:str):
    row(id)
    with db() as c: return load_versions(c,id)
@app.get('/api/runs/{id}/gates')
def get_gates(id:str):
    r=row(id);ev=events(id)
    with db() as c: versions=load_versions(c,id)
    return gate_report(r,ev,versions)
@app.post('/api/runs/{id}/cancel')
async def cancel(id:str):
    with db() as c:
        changed=c.execute("UPDATE runs SET status='CANCELLED',updated=? WHERE id=? AND status='RUNNING'",(time.time(),id)).rowcount
    if not changed: raise HTTPException(409,'Run is not running')
    termination=await asyncio.to_thread(supervisor.cancel_group,id)
    event(id,'Orchestrator','Cancelled by user; in-flight requests may still incur charges',{'workers':termination})
    task=TASKS.get(id)
    if task: task.cancel()
    return {'status':'CANCELLED'}
@app.get('/api/runs/{id}/events')
async def stream(id:str):
    row(id)
    async def generate():
        last=0
        while True:
            for e in events(id):
                if e['id']>last: last=e['id']; yield 'data: '+json.dumps(e)+'\n\n'
            if row(id)['status']!='RUNNING': yield 'event: done\ndata: {}\n\n'; break
            await asyncio.sleep(.5)
    return StreamingResponse(generate(),media_type='text/event-stream')
@app.get('/api/runs/{id}/sample')
def get_sample(id:str):
    r=row(id)
    ev=events(id)
    with db() as c:
        versions=load_versions(c,id)
        if not certificate_current(c,r,ev,versions): raise HTTPException(403,'Sandbox release evidence is missing, stale, or incomplete')
    return demo_sample(r['kind']) if r['kind'] in ('supplier_reconciliation','capacity') else sample(r['kind'])
@app.post('/api/runs/{id}/execute')
def run_app(id:str,body:AppInput):
    r=row(id)
    ev=events(id)
    with db() as c:
        versions=load_versions(c,id)
        if not certificate_current(c,r,ev,versions): raise HTTPException(403,'Sandbox release evidence is missing, stale, or incomplete')
    try: return execute(r['program'],body.data)
    except (ValueError,TypeError) as e: raise HTTPException(422,str(e))
@app.get('/api/runs/{id}/export/{kind}')
def export_run(id:str,kind:Literal['dossier','tests','release','business-case','source']):
    r=row(id); ev=events(id)
    with db() as c:
        versions=load_versions(c,id); certificate=latest_certificate(c,id)
    r['release_certificate']=certificate
    report=gate_report(r,ev,versions); report['certificate']=certificate
    try: content,mime,filename=make_export(kind,r,ev,versions,report)
    except ValueError as e: raise HTTPException(404,str(e))
    return Response(content,media_type=mime,headers={'Content-Disposition':f'attachment; filename="{filename}"','X-Content-Type-Options':'nosniff'})
@app.post('/api/business-case')
def calc(a:Assumptions):
    try: return business(**a.model_dump())
    except ValueError as e: raise HTTPException(422,str(e))
