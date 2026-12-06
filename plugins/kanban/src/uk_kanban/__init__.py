from pathlib import Path
from typing import Literal

from fastapi import Depends
from pydantic import BaseModel

from ukernel import Module


class Move(BaseModel):
    status:Literal['todo','doing','done']
def setup(ctx):
    tasks=ctx.require('projects.tasks');move=ctx.require('projects.move')
    ctx.router.get('/tasks')(tasks)
    @ctx.router.patch('/tasks/{task_id}',dependencies=[Depends(ctx.permission('projects.write'))])
    def update(task_id:str,body:Move): return move(task_id,body.status)
def module(): return Module('kanban','Kanban','leaf','projects',('projects.tasks','projects.move'),assets=Path(__file__).parent/'static',setup=setup,icon='kanban',permissions=('projects.write',))
