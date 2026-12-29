"""Explicit opportunity-level estimates, separated from execution runs."""
import math,uuid,time

def init_portfolio(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS opportunities(id TEXT PRIMARY KEY,title TEXT NOT NULL,annual_value REAL NOT NULL,benefit_group TEXT NOT NULL,overlap REAL NOT NULL,created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS opportunity_runs(opportunity_id TEXT NOT NULL,run_id TEXT PRIMARY KEY, FOREIGN KEY(opportunity_id) REFERENCES opportunities(id));''')

def create(c,title,annual_value,benefit_group,overlap):
    if not title.strip() or len(title)>200:raise ValueError('Title must be 1–200 characters')
    if not math.isfinite(annual_value) or annual_value<0 or annual_value>1e9:raise ValueError('Annual value is out of range')
    if not math.isfinite(overlap) or not 0<=overlap<=1:raise ValueError('Overlap must be between 0 and 1')
    if len(benefit_group)>120:raise ValueError('Benefit group is too long')
    id=uuid.uuid4().hex;group=benefit_group.strip() or id
    c.execute('INSERT INTO opportunities VALUES(?,?,?,?,?,?)',(id,title.strip(),annual_value,group,overlap,time.time()));return id

def assign(c,opp_id,run_id):
    if not c.execute('SELECT 1 FROM opportunities WHERE id=?',(opp_id,)).fetchone():raise ValueError('Opportunity not found')
    if not c.execute('SELECT 1 FROM runs WHERE id=?',(run_id,)).fetchone():raise ValueError('Run not found')
    c.execute('INSERT INTO opportunity_runs VALUES(?,?) ON CONFLICT(run_id) DO UPDATE SET opportunity_id=excluded.opportunity_id',(opp_id,run_id))

def metrics(c):
    opportunities=[dict(r) for r in c.execute('SELECT * FROM opportunities ORDER BY created DESC')]
    groups={}
    for o in opportunities:groups.setdefault(o['benefit_group'],[]).append(o)
    gross=sum(o['annual_value'] for o in opportunities);dedup=0
    for values in groups.values():
        amounts=sorted((x['annual_value'] for x in values),reverse=True)
        # The largest estimate is retained; the most conservative declared overlap applies to the rest.
        overlap=max(x['overlap'] for x in values)
        dedup+=amounts[0]+sum(amounts[1:])*(1-overlap)
    for o in opportunities:
        o['runs']=[dict(r) for r in c.execute('SELECT r.id,r.status,r.mode,r.created FROM runs r JOIN opportunity_runs x ON x.run_id=r.id WHERE x.opportunity_id=? ORDER BY r.created DESC',(o['id'],))]
    return {'opportunities':opportunities,'count':len(opportunities),'gross_annual_capacity_value':round(gross,2),'deduplicated_annual_capacity_value':round(dedup,2),'assumption':'Estimates are potential recovered capacity, not cash savings. The largest estimate per benefit group is retained; the maximum declared overlap reduces the remainder. Repeated runs do not add value.'}
