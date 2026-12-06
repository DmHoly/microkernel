from pathlib import Path
from statistics import mean
from ukernel import Module
from fastapi import HTTPException

def setup(ctx):
    query=ctx.require('data.query')
    @ctx.router.get('/fit')
    def fit():
        rows=query()
        if len(rows)<2: raise HTTPException(422,'Need two observations')
        x,y=[r['x'] for r in rows],[r['y'] for r in rows]; mx,my=mean(x),mean(y)
        var=sum((v-mx)**2 for v in x)
        if not var: raise HTTPException(422,'Constant x')
        slope=sum((a-mx)*(b-my) for a,b in zip(x,y))/var
        return {'slope':slope,'intercept':my-slope*mx,'samples':len(rows)}

def module(): return Module('ml','Linear regression','leaf','data',('data.query',),assets=Path(__file__).parent/'static',setup=setup)
