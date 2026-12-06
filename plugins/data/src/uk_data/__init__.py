from pathlib import Path
from pydantic import BaseModel, ConfigDict
from fastapi import Depends
from ukernel import Module

class Row(BaseModel):
    model_config=ConfigDict(allow_inf_nan=False)
    x:float
    y:float

DEFAULT=[{'x':1,'y':2.1},{'x':2,'y':3.9},{'x':3,'y':6.2},{'x':4,'y':8.0}]
def setup(ctx):
    def query(): return ctx.store.get('rows',DEFAULT)
    ctx.provide('data.query',query)
    ctx.router.get('/rows')(query)
    @ctx.router.put('/rows',dependencies=[Depends(ctx.permission('data.write'))])
    def replace(rows:list[Row]):
        from fastapi import HTTPException
        if len(rows)>10000: raise HTTPException(422,'Maximum 10000 rows')
        result=ctx.store.set('rows',[r.model_dump() for r in rows]);ctx.events.emit('data.updated',{'count':len(result)});return result

def module(): return Module('data','Data',provides=('data.query',),assets=Path(__file__).parent/'static',setup=setup,permission='data.read')
