from pathlib import Path
from statistics import mean
from ukernel import Module

def setup(ctx):
    query=ctx.require('data.query')
    @ctx.router.get('/summary')
    def summary():
        rows=query(); return {'count':len(rows),'mean_y':mean(r['y'] for r in rows) if rows else None}

def module(): return Module('report','Reporting','leaf','data',('data.query',),assets=Path(__file__).parent/'static',setup=setup)
