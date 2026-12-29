"""Portable, in-memory reports; no artifact paths are accepted from callers."""
import io,json,re,zipfile
from .fixtures import sample
from .versions import version_intact

def redact(value):
    if isinstance(value,dict):
        return {k:('[REDACTED]' if any(x in k.lower() for x in ('api_key','password','secret','token_value')) else redact(v)) for k,v in value.items()}
    if isinstance(value,list):return [redact(v) for v in value]
    if isinstance(value,str):
        value=re.sub(r'\bsk-[A-Za-z0-9_-]{16,}\b','[REDACTED]',value)
        return re.sub(r'(?i)(api[_ -]?key|password|secret)\s*[:=]\s*[^\s,;]+',r'\1=[REDACTED]',value)
    return value

def json_bytes(value):return json.dumps(redact(value),indent=2,ensure_ascii=True).encode()
def archive(files):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for name,value in files.items():z.writestr(name,value if isinstance(value,bytes) else value.encode())
    return buf.getvalue()

def make_export(kind,run,events,versions,gates):
    if kind=='dossier':
        return json_bytes({'run':run,'events':events,'versions':versions,'gates':gates,'notice':'Sandbox evaluation only; no production approval.'}),'application/json','dossier.json'
    if kind=='tests':return json_bytes({'versions':[{'version':v['version'],'report':v['report'],'suite':v['suite'],'baseline':v['baseline']} for v in versions]}),'application/json','test-report.json'
    if kind=='release':return json_bytes(gates),'application/json','release-report.json'
    if kind=='business-case':
        case=next((e['artifact'] for e in events if e['agent']=='Business Value' and e.get('artifact')),None)
        if case is None:raise ValueError('Business case is unavailable')
        return json_bytes(case),'application/json','business-case.json'
    if kind=='source':
        if not versions:raise ValueError('No application version is available')
        v=versions[-1]
        if any(redact(v[key])!=v[key] for key in ('source','suite','report')): raise ValueError('Source package contains possible secrets and cannot be exported without changing its validation hashes')
        stored_manifest=next((e['artifact'] for e in reversed(events) if e['agent']=='Orchestrator' and e['message']=='Validated application manifest'),None)
        files={'application.json':json_bytes(v['source']),'test-suite.json':json_bytes(v['suite']),'validation-report.json':json_bytes(v['report']),'release-report.json':json_bytes(gates),'sample-inputs.json':json_bytes(sample(run['kind'])),'artifact-manifest.json':json_bytes({'version':v['version'],'source_hash':v['source_hash'],'suite_hash':v['suite_hash'],'report_hash':v['report_hash'],'runtime_hash':v['report'].get('runtime_hash'),'matches_current_runtime':version_intact(v),'hash_encoding':'SHA-256 of UTF-8 canonical JSON with sorted keys, compact separators and ASCII escaping'}),'README.txt':'Prometheus restricted JSON definition. Requires the Prometheus project runtime; it is not standalone software. From the Prometheus directory, run: .venv/bin/python -m backend.cli PATH/application.json PATH/sample-inputs.json. Human review required. Hashes refer to the unmodified stored artifacts.\n'}
        requirements=next((e['artifact'] for e in events if e['agent']=='Orchestrator' and e['message']=='Recorded curated baseline requirements'),None)
        if requirements is not None:files['requirements.json']=json_bytes(requirements)
        if stored_manifest is not None:
            files['manifest.json']=json_bytes(stored_manifest)
            files['input-schema.json']=json_bytes(stored_manifest['input_schema'])
            files['output-schema.json']=json_bytes(stored_manifest['output_schema'])
        return archive(files),'application/zip','application-source.zip'
    raise ValueError('Unknown export type')
