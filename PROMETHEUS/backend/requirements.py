"""Curated prototype acceptance criteria; these are not approval of a user's full problem."""
CATALOG={
'supplier_reconciliation':[
 ('REQ-ONTIME','Identify supply available on or before the required date.'),
 ('REQ-LATE','Identify fully committed supply arriving after the required date.'),
 ('REQ-SHORT','Report quantities for which commitments are insufficient.'),
 ('REQ-NO-DOUBLE','Do not allocate the same supplier quantity to multiple requirements.'),
 ('REQ-PLANT','Allocate only within the same plant.'),
 ('REQ-CANCEL','Exclude cancelled supplier commitments.'),
 ('REQ-INVALID','Reject negative quantities.'),
 ('REQ-DUPLICATE','Reject duplicate requirement identifiers.'),
 ('REQ-EMPTY','Handle empty input datasets.')],
'capacity':[
 ('REQ-001','Flag workloads exceeding available capacity.'),('REQ-002','Identify workloads within capacity.'),('REQ-003','Handle zero net capacity explicitly.'),('REQ-004','Treat exactly full capacity as within capacity.'),('REQ-005','Identify missing capacity records.'),('REQ-006','Aggregate work orders by work center, plant and period.'),('REQ-007','Reject negative available hours.'),('REQ-008','Reject downtime exceeding available hours.')],
'inventory':[
 ('REQ-001','Allocate usable inventory without double counting.'),('REQ-002','Treat missing inventory as unavailable.'),('REQ-003','Reject reservations exceeding inventory.'),('REQ-004','Respect plant boundaries.')],
'quality':[
 ('REQ-001','Calculate a weighted defect rate using inspected units.'),('REQ-002','Reject defective quantities above inspected quantities.'),('REQ-003','Handle empty inspection data.'),('REQ-004','Represent an undefined zero-denominator rate explicitly.')],
'purchase_order':[
 ('REQ-001','Calculate overdue outstanding quantities.'),('REQ-002','Flag receipts above ordered quantity.'),('REQ-003','Reject receipts referencing unknown order lines.'),('REQ-004','Exclude cancelled order lines.'),('REQ-005','Exclude receipts after the as-of date.')]
}

def catalog(kind):
    if kind not in CATALOG:raise ValueError('Unsupported category')
    return {'category':kind,'status':'CURATED_BASELINE','requirements':[{'id':id,'description':description,'critical':True} for id,description in CATALOG[kind]],'limitation':'Baseline criteria do not constitute approval or complete coverage of the submitted problem.'}
