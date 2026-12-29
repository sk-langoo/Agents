"""Data-only assertions evaluated against the same restricted runtime as applications."""
import hashlib,json,time
from pathlib import Path
from typing import Any,Literal
from pydantic import BaseModel,Field,ConfigDict,field_validator,model_validator
from .supervisor import execute

class Assertion(BaseModel):
    model_config=ConfigDict(extra='forbid')
    operator:Literal['equals','not_equals','greater_than','less_than','contains','is_empty','is_not_empty','length_equals','approximately_equals','field_exists','unique','matches_allowed_values']
    path:str=Field(pattern=r'^/(?:[A-Za-z0-9_]+)(?:/[A-Za-z0-9_]+)*$',max_length=200)
    expected:Any=None

class Case(BaseModel):
    model_config=ConfigDict(extra='forbid')
    test_id:str=Field(pattern=r'^QA-[0-9]{3}$')
    name:str=Field(min_length=4,max_length=150)
    requirement_ids:list[str]=Field(min_length=1,max_length=10)
    inputs:dict[str,Any]
    assertions:list[Assertion]=Field(default_factory=list,max_length=20)
    expected_error:str | None=Field(default=None,min_length=1,max_length=200)
    @model_validator(mode='after')
    def has_expectation(self):
        if bool(self.assertions)==bool(self.expected_error): raise ValueError('Specify assertions or an expected error, but not both')
        return self

class Suite(BaseModel):
    model_config=ConfigDict(extra='forbid')
    requirements:list[str]=Field(min_length=1,max_length=30)
    cases:list[Case]=Field(min_length=1,max_length=30)
    @field_validator('requirements')
    @classmethod
    def unique_req(cls,v):
        if len(set(v))!=len(v):raise ValueError('Duplicate requirements')
        return v

def runtime_fingerprint():
    root=Path(__file__).resolve().parent
    h=hashlib.sha256()
    for name in ('runtime.py','worker.py','supervisor.py','operations.py','expressions.py','limits.py','qa.py','contracts.py','baseline.py','fixtures.py','requirements.py','versions.py','gates.py','main.py','mutation.py','design_review.py','security_review.py','browser_validation.py','release.py','resource_review.py','problem_review.py'):
        h.update(name.encode());h.update((root/name).read_bytes() if (root/name).exists() else b'MISSING')
    return h.hexdigest()

def digest(value): return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def validate_suite(value,expected_requirements=None,kind=None):
    suite=Suite.model_validate(value)
    if expected_requirements is not None and set(suite.requirements)!=set(expected_requirements):raise ValueError('Test suite must preserve approved requirement IDs')
    ids=[x.test_id for x in suite.cases]
    if len(set(ids))!=len(ids):raise ValueError('Duplicate test identifiers')
    covered=set(); fingerprints=set()
    if kind:
        from .contracts import schemas,OUTPUTS
        from jsonschema import Draft202012Validator,FormatChecker
        input_schema,_=schemas(kind)
        allowed_fields=set(OUTPUTS[kind])
    for case in suite.cases:
        if kind and not case.expected_error:
            try: Draft202012Validator(input_schema,format_checker=FormatChecker()).validate(case.inputs)
            except Exception as e: raise ValueError('Test input does not match declared input schema') from e
        if not set(case.requirement_ids)<=set(suite.requirements):raise ValueError('Test references unknown requirement')
        covered.update(case.requirement_ids)
        fingerprint=digest({'inputs':case.inputs,'assertions':[x.model_dump() for x in case.assertions],'expected_error':case.expected_error})
        if fingerprint in fingerprints:raise ValueError('Duplicate functional test')
        fingerprints.add(fingerprint)
        seen={}
        for a in case.assertions:
            if not (a.path=='/rows' or a.path.startswith('/rows/')):raise ValueError('Assertions must reference rows')
            if kind and a.path!='/rows':
                parts=a.path.strip('/').split('/')
                if len(parts)!=3 or not parts[1].isdigit() or parts[2] not in allowed_fields:raise ValueError('Assertion references undeclared output field')
            if a.operator=='equals':
                if a.path in seen and seen[a.path]!=a.expected:raise ValueError('Contradictory assertions')
                seen[a.path]=a.expected
    if covered!=set(suite.requirements):raise ValueError('Acceptance criteria coverage incomplete')
    return suite

def resolve(value,path):
    for part in path.strip('/').split('/'):
        if isinstance(value,list) and part.isdigit():value=value[int(part)]
        elif isinstance(value,dict) and part in value:value=value[part]
        else:raise ValueError('Path does not exist: '+path)
    return value

def evaluate(a,actual):
    op=a.operator;expected=a.expected
    if op=='equals':return actual==expected
    if op=='not_equals':return actual!=expected
    if op=='greater_than':return actual>expected
    if op=='less_than':return actual<expected
    if op=='contains':return expected in actual
    if op=='is_empty':return len(actual)==0
    if op=='is_not_empty':return len(actual)>0
    if op=='length_equals':return len(actual)==expected
    if op=='approximately_equals':return abs(float(actual)-float(expected))<=1e-6
    if op=='field_exists':return True
    if op=='unique':return len(actual)==len(set(actual))
    if op=='matches_allowed_values':return all(x in expected for x in actual)
    raise ValueError('Unsupported operator')

def run_suite(program,value,executor=execute):
    suite=validate_suite(value); report=[]; source_hash=digest(program);suite_hash=digest(value)
    for case in suite.cases:
        start=time.monotonic(); assertions=[]
        try:
            result=executor(program,case.inputs)
            if case.expected_error: raise AssertionError('Expected input rejection but execution succeeded')
            for a in case.assertions:
                try:
                    actual=resolve(result,a.path); passed=evaluate(a,actual)
                    assertions.append({'path':a.path,'operator':a.operator,'expected':a.expected,'actual':actual,'passed':bool(passed)})
                except (ValueError,KeyError,IndexError,TypeError) as e: assertions.append({'path':a.path,'operator':a.operator,'expected':a.expected,'error':str(e),'passed':False})
            status='PASSED' if all(a['passed'] for a in assertions) else 'FAILED'
        except ValueError as e:
            matched=bool(case.expected_error and case.expected_error.lower() in str(e).lower())
            status='PASSED' if matched else 'ERROR';assertions.append({'expected_error':case.expected_error,'actual_error':str(e),'passed':matched})
        except Exception as e: status='ERROR';assertions.append({'error':str(e),'passed':False})
        report.append({'test_id':case.test_id,'status':status,'assertions':assertions,'duration_ms':round((time.monotonic()-start)*1000,2)})
    return {'source_hash':source_hash,'suite_hash':suite_hash,'runtime_version':'1','runtime_hash':runtime_fingerprint(),'coverage':{'covered':len(suite.requirements),'total':len(suite.requirements)},'tests':report,'passed':all(r['status']=='PASSED' for r in report)}


def review_suite(value, kind, requirement_ids, requirements_hash, architecture_hash):
    """Review a frozen data-only suite before engineering executes it.

    ``requirement_ids`` are approved acceptance-criterion identifiers; callers
    must pass the actual approved artifacts' hashes, not model-provided claims.
    This deterministic structural review does not prove test independence or
    that every natural-language requirement has been correctly interpreted.
    """
    findings = []
    if not all(isinstance(h, str) and len(h) == 64 and all(c in '0123456789abcdef' for c in h) for h in (requirements_hash, architecture_hash)):
        findings.append('Approved requirement and architecture hashes are required')
    try:
        suite = validate_suite(value, requirement_ids, kind)
    except Exception as exc:
        return {'approved': False, 'suite_hash': digest(value), 'requirements_hash': requirements_hash,
                'architecture_hash': architecture_hash, 'findings': findings + [str(exc)],
                'coverage': {'covered': [], 'missing': list(requirement_ids)}}
    covered = set()
    positive = negative = False
    for case in suite.cases:
        meaningful = bool(case.expected_error)
        if case.expected_error:
            negative = True
        else:
            positive = True
            for assertion in case.assertions:
                if assertion.operator == 'field_exists' or (assertion.path == '/rows' and assertion.operator == 'is_not_empty'):
                    findings.append(f'{case.test_id}: output-existence check is vacuous')
                else:
                    meaningful = True
        if not meaningful:
            findings.append(f'{case.test_id}: no meaningful behavioral expectation')
        else:
            covered.update(case.requirement_ids)
    if not positive:
        findings.append('At least one positive behavioral test is required')
    if not negative:
        findings.append('At least one negative test is required')
    missing = sorted(set(requirement_ids) - covered)
    if missing:
        findings.append('Mandatory acceptance criteria lack meaningful coverage')
    return {'approved': not findings, 'suite_hash': digest(value), 'requirements_hash': requirements_hash,
            'architecture_hash': architecture_hash, 'findings': findings,
            'coverage': {'covered': sorted(covered), 'missing': missing},
            'review_type': 'deterministic structural review',
            'limitation': 'Does not prove natural-language interpretation, independence, or completeness of domain invariants'}
