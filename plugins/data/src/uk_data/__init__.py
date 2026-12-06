from pathlib import Path

from fastapi import Depends
from pydantic import BaseModel, ConfigDict

from ukernel import Module


class Row(BaseModel):
    model_config=ConfigDict(allow_inf_nan=False)
    x:float
    y:float

DEFAULT=[{'x':1,'y':2.4},{'x':2,'y':4.3},{'x':3,'y':6.9},{'x':4,'y':8.2},{'x':5,'y':10.6},{'x':6,'y':12.1},
         {'x':7,'y':14.9},{'x':8,'y':16.2},{'x':9,'y':18.7},{'x':10,'y':20.3},{'x':11,'y':22.8},{'x':12,'y':24.4}]
def setup(ctx):
    def query(): return ctx.store.get('rows',DEFAULT)
    ctx.provide('data.query',query)
    ctx.router.get('/rows')(query)
    @ctx.router.put('/rows',dependencies=[Depends(ctx.permission('data.write'))])
    def replace(rows:list[Row]):
        from fastapi import HTTPException
        if len(rows)>10000: raise HTTPException(422,'Maximum 10000 rows')
        result=ctx.store.set('rows',[r.model_dump() for r in rows]);ctx.events.emit('data.updated',{'count':len(result)});return result

def module(): return Module('data','Data',provides=('data.query',),assets=Path(__file__).parent/'static',setup=setup,permission='data.read',permissions=('data.write',),icon='database')
