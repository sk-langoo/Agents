SUPPLIER = {'kind':'supplier_reconciliation','rules':{'exclude_status':'cancelled','risk_labels':{'ON_TRACK':'On track','LATE':'Late','SHORTFALL':'Shortfall','NO_COMMITMENT':'No commitment'},'actions':{'ON_TRACK':'No action required','LATE':'Expedite late delivery','SHORTFALL':'Source remaining quantity and review late exposure','NO_COMMITMENT':'Request supplier commitment'}}}
CAPACITY = {'kind':'capacity','rules':{'overload_threshold':1.0,'overload_action':'Review and rebalance the schedule','normal_action':'Monitor capacity'}}
INVENTORY={'kind':'inventory','rules':{'alert_action':'Review and source shortage','normal_action':'Monitor inventory'}}
QUALITY={'kind':'quality','rules':{'alert_action':'Investigate quality issue','normal_action':'Monitor inspections','recurrence_count':2}}
PURCHASE_ORDER={'kind':'purchase_order','rules':{'alert_action':'Review supplier follow-up','normal_action':'No action required'}}
PROGRAMS={'supplier_reconciliation':SUPPLIER,'capacity':CAPACITY,'inventory':INVENTORY,'quality':QUALITY,'purchase_order':PURCHASE_ORDER}
def sample(kind):
    if kind=='inventory':return {'as_of_date':'2027-01-01','inventory':[{'part_id':'P1','plant':'Northstar','available_quantity':100,'reserved_quantity':20,'inventory_date':'2027-01-01'}], 'requirements':[{'requirement_id':'R1','part_id':'P1','plant':'Northstar','required_quantity':50,'required_date':'2027-01-02','priority':'high'},{'requirement_id':'R2','part_id':'P1','plant':'Northstar','required_quantity':50,'required_date':'2027-01-03','priority':'critical'}]}
    if kind=='quality':return {'inspections':[{'inspection_id':'I1','inspection_date':'2027-01-01','plant':'Northstar','product_id':'P1','inspection_quantity':100,'defective_quantity':5,'defect_category':'surface','severity':'high'},{'inspection_id':'I2','inspection_date':'2027-01-02','plant':'Northstar','product_id':'P1','inspection_quantity':50,'defective_quantity':5,'defect_category':'surface','severity':'medium'}]}
    if kind=='purchase_order':return {'as_of_date':'2027-01-05','orders':[{'purchase_order_id':'PO1','line_id':'1','supplier_id':'S1','supplier_name':'Apex','part_id':'P1','ordered_quantity':100,'promised_delivery_date':'2027-01-01','order_status':'open','plant':'Northstar'}],'receipts':[{'receipt_id':'RC1','purchase_order_id':'PO1','line_id':'1','received_quantity':60,'receipt_date':'2027-01-02'}]}

    if kind == 'capacity': return {'capacities':[{'work_center_id':'WC-1','plant':'Northstar','period':'2027-W01','available_hours':40,'planned_downtime_hours':0},{'work_center_id':'WC-2','plant':'Northstar','period':'2027-W01','available_hours':40,'planned_downtime_hours':0}],'workloads':[{'work_order_id':'WO-1','work_center_id':'WC-1','plant':'Northstar','period':'2027-W01','planned_hours':48,'priority':'high'},{'work_order_id':'WO-2','work_center_id':'WC-2','plant':'Northstar','period':'2027-W01','planned_hours':32,'priority':'medium'}]}
    req=[]; com=[]
    plants=['Northstar Precision Works','Harbor Industrial Systems','Summit Advanced Components']
    for i in range(1,31):
        part=f'P-{(i-1)%10+1:02}'; plant=plants[(i-1)%3]; dt=f'2027-02-{(i-1)%20+1:02}'
        req.append({'requirement_id':f'R-{i:03}','work_order_id':f'WO-{i:03}','part_id':part,'part_description':f'Component {(i-1)%10+1}','required_quantity':100,'required_date':dt,'plant':plant,'priority':'critical' if i%7==0 else 'high' if i%3==0 else 'medium'})
        if i%5:
            com.append({'commitment_id':f'C-{i:03}','purchase_order_id':f'PO-{i:03}','supplier_id':f'S-{i%6+1}','supplier_name':['Apex Alloy Supply','Meridian Fasteners','Vector Machined Components','Atlas Industrial Materials','Horizon Bearings','Pioneer Electronics'][i%6],'part_id':part,'committed_quantity':60 if i%4==0 else 100,'committed_delivery_date':f'2027-02-{min((i-1)%20+1+(3 if i%3==0 else 0),28):02}','commitment_status':'confirmed','plant':plant})
    return {'as_of_date':'2027-01-25','requirements':req,'commitments':com}

def qa_fixture(kind):
    if kind in ('inventory','quality','purchase_order'):
        import copy
        def case(n,name,inputs,assertions=None,expected_error=None):
            result={'test_id':f'QA-{n:03}','name':name,'requirement_ids':[f'REQ-{n:03}'],'inputs':inputs}
            if expected_error:result['expected_error']=expected_error
            else:result['assertions']=[{'operator':'equals','path':p,'expected':v} for p,v in assertions]
            return result
        d=sample(kind);cases=[]
        if kind=='inventory':
            cases.append(case(1,'Allocate without double counting',d,[('/rows/0/status','ON_TRACK'),('/rows/1/shortage_quantity',20)]))
            x=copy.deepcopy(d);x['inventory']=[];cases.append(case(2,'Missing inventory is unavailable',x,[('/rows/0/shortage_quantity',50)]))
            x=copy.deepcopy(d);x['inventory'][0]['reserved_quantity']=101;cases.append(case(3,'Reject over-reservation',x,expected_error='reserved'))
            x=copy.deepcopy(d);x['requirements'][0]['plant']='Other';cases.append(case(4,'Enforce plant boundaries',x,[('/rows/0/shortage_quantity',50)]))
        elif kind=='quality':
            cases.append(case(1,'Weighted quality rate',d,[('/rows/0/status','REVIEW'),('/rows/0/defect_rate_percent',6.67)]))
            x=copy.deepcopy(d);x['inspections'][0]['defective_quantity']=101;cases.append(case(2,'Reject excessive defective units',x,expected_error='defective quantity'))
            x=copy.deepcopy(d);x['inspections']=[];cases.append(case(3,'Empty inspection list',x,[('/rows',[])]))
            x=copy.deepcopy(d);x['inspections']=[{**x['inspections'][0],'inspection_quantity':0,'defective_quantity':0}];cases.append(case(4,'Zero denominator is undefined',x,[('/rows/0/defect_rate_percent',None)]))
        else:
            cases.append(case(1,'Overdue partial order',d,[('/rows/0/status','OVERDUE'),('/rows/0/outstanding_quantity',40)]))
            x=copy.deepcopy(d);x['receipts'][0]['received_quantity']=110;cases.append(case(2,'Flag over-receipt',x,[('/rows/0/status','OVER_RECEIPT')]))
            x=copy.deepcopy(d);x['receipts'][0]['line_id']='unknown';cases.append(case(3,'Reject unknown order line',x,expected_error='unknown order line'))
            x=copy.deepcopy(d);x['orders'][0]['order_status']='cancelled';cases.append(case(4,'Exclude cancelled lines',x,[('/rows',[])]))
            x=copy.deepcopy(d);x['receipts'][0]['receipt_date']='2027-01-06';cases.append(case(5,'Exclude future receipts',x,[('/rows/0/outstanding_quantity',100)]))
        return {'requirements':[f'REQ-{n:03}' for n in range(1,len(cases)+1)],'cases':cases}
    if kind=='capacity':
        import copy
        d=sample('capacity')
        def case(n,name,inputs,path=None,expected=None,error=None):
            result={'test_id':f'QA-{n:03}','name':name,'requirement_ids':[f'REQ-{n:03}'],'inputs':inputs}
            if error:result['expected_error']=error
            else:result['assertions']=[{'operator':'equals','path':path,'expected':expected}]
            return result
        cases=[case(1,'Overloaded center',d,'/rows/0/status','OVERLOADED'),case(2,'Within capacity',d,'/rows/1/status','ON_TRACK')]
        x=copy.deepcopy(d);x['capacities'][0]['planned_downtime_hours']=40;cases.append(case(3,'Handle zero capacity',x,'/rows/0/status','NO_CAPACITY'))
        x=copy.deepcopy(d);x['workloads'][0]['planned_hours']=40;cases.append(case(4,'Exactly full capacity',x,'/rows/0/status','ON_TRACK'))
        x=copy.deepcopy(d);x['workloads'][0]['work_center_id']='WC-X';cases.append(case(5,'Missing capacity record',x,'/rows/2/status','MISSING_CAPACITY'))
        x=copy.deepcopy(d);x['workloads'].append({**x['workloads'][0],'work_order_id':'WO-3','planned_hours':2});cases.append(case(6,'Aggregate multiple orders',x,'/rows/0/planned_hours',50))
        x=copy.deepcopy(d);x['capacities'][0]['available_hours']=-1;cases.append(case(7,'Reject negative availability',x,error='available_hours'))
        x=copy.deepcopy(d);x['capacities'][0]['planned_downtime_hours']=41;cases.append(case(8,'Reject excessive downtime',x,error='downtime'))
        x=copy.deepcopy(d);x['capacities'][0]['planned_downtime_hours']=10;cases.append(case(9,'Subtract planned downtime',x,'/rows/0/available_hours',30));cases[-1]['requirement_ids']=['REQ-001']
        x=copy.deepcopy(d);x['capacities'][0]['planned_downtime_hours']=10;cases.append(case(10,'Use net capacity denominator',x,'/rows/0/utilization_percent',160));cases[-1]['requirement_ids']=['REQ-002']
        return {'requirements':[f'REQ-{n:03}' for n in range(1,9)],'cases':cases}
    req=lambda i:{'requirement_id':i,'work_order_id':'WO-'+i,'part_id':'P1','part_description':'Synthetic part','required_quantity':10,'required_date':'2027-02-01','plant':'Northstar','priority':'high'}
    com=lambda i,qty,dt,plant='Northstar',status='confirmed':{'commitment_id':i,'purchase_order_id':'PO-'+i,'supplier_id':'S1','supplier_name':'Apex','part_id':'P1','committed_quantity':qty,'committed_delivery_date':dt,'commitment_status':status,'plant':plant}
    def data(rs,cs):return {'as_of_date':'2027-01-01','requirements':rs,'commitments':cs}
    def case(n,name,reqid,rs,cs,asserts):return {'test_id':f'QA-{n:03}','name':name,'requirement_ids':[reqid],'inputs':data(rs,cs),'assertions':[{'operator':'equals','path':p,'expected':v} for p,v in asserts]}
    return {'requirements':['REQ-ONTIME','REQ-LATE','REQ-SHORT','REQ-NO-DOUBLE','REQ-PLANT','REQ-CANCEL','REQ-INVALID','REQ-DUPLICATE','REQ-EMPTY'],'cases':[
      case(1,'On-time supply','REQ-ONTIME',[req('R1')],[com('C1',10,'2027-02-01')],[('/rows/0/status','ON_TRACK'),('/rows/0/on_time_quantity',10)]),
      case(2,'Late supply','REQ-LATE',[req('R1')],[com('C1',10,'2027-02-02')],[('/rows/0/status','LATE'),('/rows/0/late_quantity',10)]),
      case(3,'Quantity shortfall','REQ-SHORT',[req('R1')],[com('C1',4,'2027-02-01')],[('/rows/0/status','SHORTFALL'),('/rows/0/uncommitted_quantity',6)]),
      case(4,'Supply not counted twice','REQ-NO-DOUBLE',[req('R1'),req('R2')],[com('C1',10,'2027-02-01')],[('/rows/0/status','ON_TRACK'),('/rows/1/status','NO_COMMITMENT')]),
      case(5,'Separate plants','REQ-PLANT',[req('R1')],[com('C1',10,'2027-02-01','Other')],[('/rows/0/status','NO_COMMITMENT')]),
      case(6,'Cancelled supply excluded','REQ-CANCEL',[req('R1')],[com('C1',10,'2027-02-01',status='cancelled')],[('/rows/0/status','NO_COMMITMENT')]),
      {'test_id':'QA-007','name':'Reject negative quantity','requirement_ids':['REQ-INVALID'],'inputs':data([{**req('R1'),'required_quantity':-1}],[]),'expected_error':'required_quantity'},
      {'test_id':'QA-008','name':'Reject duplicate requirement','requirement_ids':['REQ-DUPLICATE'],'inputs':data([req('R1'),req('R1')],[]),'expected_error':'duplicate'},
      {'test_id':'QA-009','name':'Allow empty datasets','requirement_ids':['REQ-EMPTY'],'inputs':data([],[]),'assertions':[{'operator':'is_empty','path':'/rows'}]}]}
