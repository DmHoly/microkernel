from pathlib import Path
from statistics import mean

from fastapi import HTTPException

from ukernel import Module


def setup(ctx):
    query=ctx.require('data.query')
    def fit_rows():
        rows=query()
        if len(rows)<2: raise HTTPException(422,'Need two observations')
        x,y=[r['x'] for r in rows],[r['y'] for r in rows]; mx,my=mean(x),mean(y)
        var=sum((v-mx)**2 for v in x)
        if not var: raise HTTPException(422,'Constant x')
        slope=sum((a-mx)*(b-my) for a,b in zip(x,y,strict=True))/var; intercept=my-slope*mx
        ss_res=sum((b-(slope*a+intercept))**2 for a,b in zip(x,y,strict=True)); ss_tot=sum((b-my)**2 for b in y)
        return rows,slope,intercept,(1-ss_res/ss_tot if ss_tot else 1.0)
    @ctx.router.get('/fit')
    def fit():
        rows,slope,intercept,r2=fit_rows()
        return {'slope':slope,'intercept':intercept,'samples':len(rows),'r2':r2,'points':rows}
    @ctx.router.get('/predict')
    def predict(x:float):
        _,slope,intercept,_=fit_rows()
        return {'x':x,'y':slope*x+intercept}

def module(): return Module('ml','Linear regression','leaf','data',('data.query',),assets=Path(__file__).parent/'static',setup=setup,icon='trend')
