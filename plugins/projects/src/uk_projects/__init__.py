from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from ukernel import Module

Priority=Literal['low','medium','high']
class Task(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    priority:Priority='medium'
class Seed(Task):
    status:Literal['todo','doing','done']='todo'
class Move(BaseModel):
    status:Literal['todo','doing','done']

def setup(ctx):
    def tasks(): return ctx.store.get('tasks',[])
    def add(title,priority='medium'):
        task={'id':uuid4().hex,'title':title,'status':'todo','priority':priority}
        ctx.store.update('tasks',lambda old:old+[task],[]);return task
    def move(task_id,status):
        if status not in ('todo','doing','done'): raise ValueError('Invalid status')
        def change(old):
            if not any(t['id']==task_id for t in old): raise HTTPException(404,'Task not found')
            return [{**t,'status':status} if t['id']==task_id else t for t in old]
        return ctx.store.update('tasks',change,[])
    # Optional demo content: [[module.projects.seed]] tables in soft.toml, applied only to an empty store.
    seed=[Seed.model_validate(s) for s in ctx.config.get('seed',[])]
    if seed and ctx.store.get('tasks') is None:
        ctx.store.set('tasks',[{'id':uuid4().hex,**s.model_dump()} for s in seed])
    ctx.provide('projects.tasks',tasks);ctx.provide('projects.move',move)
    ctx.router.get('/tasks')(tasks)
    @ctx.router.post('/tasks',dependencies=[Depends(ctx.permission('projects.write'))],status_code=201)
    def create(body:Task): return add(body.title,body.priority)
    @ctx.router.patch('/tasks/{task_id}',dependencies=[Depends(ctx.permission('projects.write'))])
    def update(task_id:str,body:Move): return move(task_id,body.status)

def module(): return Module('projects','Projects',provides=('projects.tasks','projects.move'),assets=Path(__file__).parent/'static',setup=setup,permission='projects.read',permissions=('projects.write',),icon='folder')
