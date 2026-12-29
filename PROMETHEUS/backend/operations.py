"""Additional bounded manufacturing primitives; definitions contain data, not code."""
from .runtime import records,number,day,MAX_ROWS,PolicyError
from .limits import consume

def validate_extra(kind,rules):
    keys={'alert_action','normal_action'} | ({'recurrence_count'} if kind=='quality' else set())
    if set(rules)!=keys:raise PolicyError('Invalid operation rules')
    for k in ('alert_action','normal_action'):
        if not isinstance(rules[k],str) or not 1<=len(rules[k])<=160:raise PolicyError('Invalid action')
    if kind=='quality' and (type(rules['recurrence_count']) is not int or not 2<=rules['recurrence_count']<=20):raise PolicyError('Invalid recurrence threshold')

def priority(value):
    ranks={'critical':0,'high':1,'medium':2,'low':3}
    if str(value).lower() not in ranks:raise ValueError('Invalid priority')
    return ranks[str(value).lower()]

def execute_extra(kind,rules,data):
    if kind=='inventory':
        asof=day(data.get('as_of_date'),'as_of_date')
        inv=data.get('inventory')
        if not isinstance(inv,list) or len(inv)>MAX_ROWS:raise ValueError('inventory must be a bounded list')
        pools={}
        for item in inv:
            consume()
            fields=['part_id','plant','available_quantity','reserved_quantity','inventory_date']
            if not isinstance(item,dict) or any(item.get(k) is None or not str(item.get(k,'')).strip() for k in fields):raise ValueError('inventory row missing field')
            key=(str(item['part_id']),str(item['plant']))
            if key in pools:raise ValueError('duplicate inventory part and plant')
            if day(item['inventory_date'],'inventory_date')>asof:raise ValueError('inventory date is after as-of date')
            avail=number(item['available_quantity'],'available_quantity'); reserved=number(item['reserved_quantity'],'reserved_quantity')
            if reserved>avail:raise ValueError('reserved quantity exceeds available inventory')
            pools[key]=avail-reserved
        req=records(data,'requirements',['requirement_id','part_id','plant','required_quantity','required_date','priority'],'requirement_id')
        for r in req:
            consume();number(r['required_quantity'],'required_quantity');day(r['required_date'],'required_date');priority(r['priority'])
        out=[]
        for r in sorted(req,key=lambda r:(r['required_date'],priority(r['priority']),str(r['requirement_id']))):
            consume()
            key=(str(r['part_id']),str(r['plant']));need=number(r['required_quantity'],'required_quantity');allocated=min(need,pools.get(key,0));pools[key]=pools.get(key,0)-allocated
            missing=need-allocated; status='SHORTAGE' if missing>0 else 'ON_TRACK'
            out.append({**r,'allocated_quantity':allocated,'shortage_quantity':missing,'status':status,'action':rules['alert_action' if missing>0 else 'normal_action']})
        return out
    if kind=='quality':
        rows=records(data,'inspections',['inspection_id','inspection_date','plant','product_id','inspection_quantity','defective_quantity','defect_category','severity'],'inspection_id')
        groups={}
        for r in rows:
            consume()
            day(r['inspection_date'],'inspection_date');n=number(r['inspection_quantity'],'inspection_quantity');d=number(r['defective_quantity'],'defective_quantity')
            if d>n:raise ValueError('defective quantity exceeds inspection quantity')
            priority(r['severity']);key=(str(r['plant']),str(r['product_id']),str(r['defect_category']))
            g=groups.setdefault(key,{'inspection_quantity':0,'defective_quantity':0,'records':0,'severity':str(r['severity']).lower()})
            g['inspection_quantity']+=n;g['defective_quantity']+=d;g['records']+=1
            if priority(r['severity'])<priority(g['severity']):g['severity']=str(r['severity']).lower()
        out=[]
        for (plant,product,category),g in sorted(groups.items()):
            consume()
            recurring=g['records']>=rules['recurrence_count'] and g['defective_quantity']>0;high=g['severity'] in ('critical','high') and g['defective_quantity']>0
            out.append({'plant':plant,'product_id':product,'defect_category':category,**g,'defect_rate_percent':round(g['defective_quantity']/g['inspection_quantity']*100,2) if g['inspection_quantity'] else None,'status':'REVIEW' if recurring or high else 'ON_TRACK','action':rules['alert_action' if recurring or high else 'normal_action']})
        return out
    if kind=='purchase_order':
        asof=day(data.get('as_of_date'),'as_of_date');orders=data.get('orders')
        if not isinstance(orders,list) or len(orders)>MAX_ROWS:raise ValueError('orders must be a bounded list')
        keys={}
        fields=['purchase_order_id','line_id','supplier_id','supplier_name','part_id','ordered_quantity','promised_delivery_date','order_status','plant']
        for r in orders:
            consume()
            if not isinstance(r,dict) or any(r.get(k) is None or not str(r.get(k,'')).strip() for k in fields):raise ValueError('order missing field')
            key=(str(r['purchase_order_id']),str(r['line_id']))
            if key in keys:raise ValueError('duplicate purchase order line')
            number(r['ordered_quantity'],'ordered_quantity');day(r['promised_delivery_date'],'promised_delivery_date');keys[key]=r
        receipts=records(data,'receipts',['receipt_id','purchase_order_id','line_id','received_quantity','receipt_date'],'receipt_id');totals={}
        for r in receipts:
            consume()
            key=(str(r['purchase_order_id']),str(r['line_id']));qty=number(r['received_quantity'],'received_quantity');when=day(r['receipt_date'],'receipt_date')
            if key not in keys:raise ValueError('receipt references unknown order line')
            if when<=asof:totals[key]=totals.get(key,0)+qty
        out=[]
        for key,r in sorted(keys.items()):
            consume()
            if str(r['order_status']).lower()=='cancelled':continue
            ordered=number(r['ordered_quantity'],'ordered_quantity');received=totals.get(key,0);outstanding=max(0,ordered-received);due=day(r['promised_delivery_date'],'promised_delivery_date')
            overdue=max(0,(asof-due).days) if outstanding else 0
            status='OVER_RECEIPT' if received>ordered else 'OVERDUE' if overdue else 'OPEN' if outstanding else 'ON_TRACK'
            out.append({**r,'received_quantity':received,'outstanding_quantity':outstanding,'days_overdue':overdue,'status':status,'action':rules['normal_action' if status=='ON_TRACK' else 'alert_action']})
        return out
    raise PolicyError('Unsupported operation')

def execute_capacity(rules,data):
    capacities=data.get('capacities')
    if not isinstance(capacities,list) or len(capacities)>MAX_ROWS:raise ValueError('capacities must be a bounded list')
    fields=['work_center_id','plant','period','available_hours','planned_downtime_hours'];groups={}
    for r in capacities:
        consume()
        if not isinstance(r,dict) or any(r.get(k) is None or not str(r[k]).strip() for k in fields):raise ValueError('capacity row missing field')
        key=tuple(str(r[k]) for k in ('work_center_id','plant','period'))
        if key in groups:raise ValueError('duplicate capacity key')
        hours=number(r['available_hours'],'available_hours');down=number(r['planned_downtime_hours'],'planned_downtime_hours')
        if down>hours:raise ValueError('planned downtime exceeds available hours')
        groups[key]={'available_hours':hours-down,'planned_hours':0,'orders':0,'priority':'low','capacity_present':True}
    workloads=records(data,'workloads',['work_order_id','work_center_id','plant','period','planned_hours','priority'],'work_order_id')
    for r in workloads:
        consume()
        key=tuple(str(r[k]) for k in ('work_center_id','plant','period'));hours=number(r['planned_hours'],'planned_hours');priority(r['priority'])
        group=groups.setdefault(key,{'available_hours':0,'planned_hours':0,'orders':0,'priority':'low','capacity_present':False})
        group['planned_hours']+=hours;group['orders']+=1
        if priority(r['priority'])<priority(group['priority']):group['priority']=str(r['priority']).lower()
    result=[]
    for (center,plant,period),g in sorted(groups.items()):
        consume()
        available=g['available_hours'];planned=g['planned_hours'];ratio=planned/available if available else None
        status='MISSING_CAPACITY' if not g['capacity_present'] else 'NO_CAPACITY' if available==0 else 'OVERLOADED' if ratio>rules['overload_threshold'] else 'ON_TRACK'
        overload=max(0,planned-available); slack=max(0,available-planned)
        result.append({'work_center_id':center,'plant':plant,'period':period,**g,'utilization_percent':round(ratio*100,2) if ratio is not None else None,'overload_hours':overload,'slack_hours':slack,'status':status,'action':rules['normal_action' if status=='ON_TRACK' else 'overload_action'],'recommended_action':rules['normal_action' if status=='ON_TRACK' else 'overload_action'],'reason':f'{planned:g} planned hours against {available:g} net available hours.'})
    return result
