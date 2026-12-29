"""Deterministic contracts for the local prototype renderer and operation families."""
from .qa import digest
from .runtime import validate_program
from .supervisor import execute
from .fixtures import sample
from jsonschema import Draft202012Validator, FormatChecker

DATASETS={
 'supplier_reconciliation':{'requirements':['requirement_id','work_order_id','part_id','part_description','required_quantity','required_date','plant','priority'],'commitments':['commitment_id','purchase_order_id','supplier_id','supplier_name','part_id','committed_quantity','committed_delivery_date','commitment_status','plant']},
 'capacity':{'capacities':['work_center_id','plant','period','available_hours','planned_downtime_hours'],'workloads':['work_order_id','work_center_id','plant','period','planned_hours','priority']},
 'inventory':{'inventory':['part_id','plant','available_quantity','reserved_quantity','inventory_date'],'requirements':['requirement_id','part_id','plant','required_quantity','required_date','priority']},
 'quality':{'inspections':['inspection_id','inspection_date','plant','product_id','inspection_quantity','defective_quantity','defect_category','severity']},
 'purchase_order':{'orders':['purchase_order_id','line_id','supplier_id','supplier_name','part_id','ordered_quantity','promised_delivery_date','order_status','plant'],'receipts':['receipt_id','purchase_order_id','line_id','received_quantity','receipt_date']}}
STATUSES={'supplier_reconciliation':['ON_TRACK','LATE','SHORTFALL','NO_COMMITMENT'],'capacity':['ON_TRACK','OVERLOADED','NO_CAPACITY','MISSING_CAPACITY'],'inventory':['ON_TRACK','SHORTAGE'],'quality':['ON_TRACK','REVIEW'],'purchase_order':['ON_TRACK','OPEN','OVERDUE','OVER_RECEIPT']}
OUTPUTS={'supplier_reconciliation':['requirement_id','on_time_quantity','late_quantity','uncommitted_quantity','status','action'],'capacity':['work_center_id','available_hours','planned_hours','utilization_percent','status','action'],'inventory':['requirement_id','allocated_quantity','shortage_quantity','status','action'],'quality':['plant','product_id','defect_category','inspection_quantity','defective_quantity','defect_rate_percent','status','action'],'purchase_order':['purchase_order_id','line_id','received_quantity','outstanding_quantity','status','action']}

INPUT_NUMERIC={'required_quantity','committed_quantity','available_hours','planned_downtime_hours','planned_hours','available_quantity','reserved_quantity','inspection_quantity','defective_quantity','ordered_quantity','received_quantity'}
OUTPUT_NUMERIC={'on_time_quantity','late_quantity','uncommitted_quantity','available_hours','planned_hours','allocated_quantity','shortage_quantity','inspection_quantity','defective_quantity','received_quantity','outstanding_quantity'}
NULLABLE_NUMERIC={'utilization_percent','defect_rate_percent'}

def schemas(kind):
    if kind not in DATASETS:raise ValueError('Unsupported category')
    def input_field(name):
        if name in INPUT_NUMERIC:return {'anyOf':[{'type':'number','minimum':0,'maximum':1e9},{'type':'string','pattern':r'^[0-9]+(?:\.[0-9]+)?$','maxLength':32}]}
        if name.endswith('_date'):return {'type':'string','format':'date','pattern':r'^\d{4}-\d{2}-\d{2}$'}
        return {'type':'string','minLength':1,'maxLength':256}
    properties={}
    for dataset,fields in DATASETS[kind].items():
        properties[dataset]={'type':'array','maxItems':5000,'items':{'type':'object','required':fields,'properties':{f:input_field(f) for f in fields}}}
    if kind in ('supplier_reconciliation','inventory','purchase_order'):properties['as_of_date']={'type':'string','format':'date','pattern':r'^\d{4}-\d{2}-\d{2}$'}
    input_schema={'$schema':'https://json-schema.org/draft/2020-12/schema','type':'object','required':list(properties),'properties':properties}
    out={}
    for field in OUTPUTS[kind]:
        if field=='status':out[field]={'type':'string','enum':STATUSES[kind]}
        elif field in OUTPUT_NUMERIC:out[field]={'type':'number'}
        elif field in NULLABLE_NUMERIC:out[field]={'type':['number','null']}
        else:out[field]={'type':'string'}
    output_schema={'$schema':'https://json-schema.org/draft/2020-12/schema','type':'object','required':['rows'],'properties':{'rows':{'type':'array','maxItems':10000,'items':{'type':'object','required':OUTPUTS[kind],'properties':out}}}}
    Draft202012Validator.check_schema(input_schema);Draft202012Validator.check_schema(output_schema)
    return input_schema,output_schema

def manifest(id,kind,program,version=1):
    if kind not in DATASETS:raise ValueError('Unsupported category')
    validate_program(program)
    actual=program['rules']['base']['kind'] if program['kind']=='pipeline' else program['kind']
    if actual!=kind:raise ValueError('Program category mismatch')
    input_schema,output_schema=schemas(kind)
    return {'input_schema':input_schema,'output_schema':output_schema,'application_id':id,'version':version,'name':kind.replace('_',' ').title(),'description':'Restricted local operational prototype','category':kind,'source_hash':digest(program),'datasets':DATASETS[kind],'output_fields':OUTPUTS[kind],'allowed_statuses':STATUSES[kind],'interactions':['edit','execute','csv_export'],'export_formats':['csv'],'required_sdk':['restricted_runtime_v1'],'limits':{'input_bytes':2000000,'records_per_dataset':5000,'source_bytes':50000,'output_records':10000,'output_bytes':5000000,'execution_seconds':10},'restrictions':['local restricted prototype only','human production approval required']}

def validate_manifest(value,id,kind,program,version=1):
    return value==manifest(id,kind,program,version)

def validate_schemas(kind,program):
    input_schema,output_schema=schemas(kind); data=sample(kind)
    Draft202012Validator(input_schema,format_checker=FormatChecker()).validate(data)
    result=execute(program,data)
    Draft202012Validator(output_schema,format_checker=FormatChecker()).validate(result)
    return {'sample_rows':len(result['rows']),'source_hash':digest(program),'schema_checked':True}
