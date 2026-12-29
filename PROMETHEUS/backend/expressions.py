"""Bounded data expression language; never evaluates Python or JavaScript."""
import json,math,re,time
from .runtime import PolicyError
from .limits import consume

ARITY={'add':2,'subtract':2,'multiply':2,'divide':2,'greater':2,'less':2,'equal':2,'and':2,'or':2,'if':3,'concat':2}

def validate_expression(expr,depth=0,counter=None):
    if counter is None:counter=[0]
    counter[0]+=1
    if counter[0]>150 or depth>12:raise PolicyError('Expression complexity limit exceeded')
    if not isinstance(expr,dict) or len(expr)!=1:raise PolicyError('Expression must have one operator')
    op,value=next(iter(expr.items()))
    if op=='field':
        if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',value):raise PolicyError('Invalid field')
    elif op=='literal':
        if type(value) not in (str,int,float,bool) and value is not None:raise PolicyError('Invalid literal')
        if isinstance(value,str) and len(value)>160:raise PolicyError('Literal too large')
        if type(value) in (int,float) and (not math.isfinite(value) or abs(value)>1e9):raise PolicyError('Invalid numeric literal')
    elif op in ARITY:
        if not isinstance(value,list) or len(value)!=ARITY[op]:raise PolicyError('Invalid expression arity')
        for child in value:validate_expression(child,depth+1,counter)
    else:raise PolicyError('Unsupported expression operation')
    return counter[0]

def evaluate(expr,row):
    consume()
    op,arg=next(iter(expr.items()))
    if op=='literal':return arg
    if op=='field':
        if arg not in row:raise ValueError('Unknown field: '+arg)
        value=row[arg]
        if type(value) not in (str,int,float,bool) and value is not None:raise ValueError('Field is not scalar')
        return value
    if op=='if':return evaluate(arg[1] if evaluate(arg[0],row) else arg[2],row)
    a=evaluate(arg[0],row);b=evaluate(arg[1],row)
    if op=='equal':return a==b
    if op=='and':return bool(a) and bool(b)
    if op=='or':return bool(a) or bool(b)
    if op=='concat':
        result=str(a)+str(b)
        if len(result)>500:raise ValueError('Expression string limit exceeded')
        return result
    if op in ('greater','less'):
        if type(a) not in (int,float) or type(b) not in (int,float):raise ValueError('Comparison requires numbers')
        return a>b if op=='greater' else a<b
    if type(a) not in (int,float) or type(b) not in (int,float):raise ValueError('Arithmetic requires numbers')
    if op=='add':result=a+b
    elif op=='subtract':result=a-b
    elif op=='multiply':result=a*b
    elif op=='divide':
        if b==0:raise ValueError('Division by zero')
        result=a/b
    else:raise ValueError('Unsupported expression')
    if not math.isfinite(result) or abs(result)>1e12:raise ValueError('Expression numeric limit exceeded')
    return result

def validate_pipeline(rules):
    from .runtime import validate_program
    if set(rules)!={'base','outputs'}:raise PolicyError('Invalid pipeline rules')
    if not isinstance(rules['base'],dict) or rules['base'].get('kind')=='pipeline':raise PolicyError('Nested pipeline not supported')
    validate_program(rules['base'])
    outputs=rules['outputs']
    if not isinstance(outputs,dict) or not 1<=len(outputs)<=20:raise PolicyError('Invalid pipeline outputs')
    count=[0]
    def has_field(x):
        return isinstance(x,dict) and ('field' in x or any(has_field(v) for v in x.values())) or isinstance(x,list) and any(has_field(v) for v in x)
    if not any(has_field(expr) for expr in outputs.values()):raise PolicyError('Pipeline must use input-derived fields')
    def has_operation(x):
        return isinstance(x,dict) and (any(k in ARITY for k in x) or any(has_operation(v) for v in x.values())) or isinstance(x,list) and any(has_operation(v) for v in x)
    if not any(has_operation(expr) for expr in outputs.values()):raise PolicyError('Pipeline must contain a supported calculation or condition')
    for name,expr in outputs.items():
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',str(name)):raise PolicyError('Invalid output field')
        validate_expression(expr,counter=count)

def apply_pipeline(rows,outputs,start):
    result=[]; output_bytes=2
    for row in rows:
        consume()
        if time.monotonic()-start>10:raise ValueError('Execution time limit exceeded')
        computed={key:evaluate(expr,row) for key,expr in outputs.items()}
        item={**row,**computed}
        # Account before adding the row, so many bounded expressions cannot
        # multiply a small input into an unbounded intermediate result.
        output_bytes+=len(json.dumps(item,allow_nan=False).encode('utf-8'))+1
        if output_bytes>5_000_000:raise ValueError('Output limit exceeded')
        result.append(item)
    return result
