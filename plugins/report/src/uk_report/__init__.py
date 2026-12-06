from pathlib import Path
from statistics import mean, pstdev

from ukernel import Module

BINS=6
def histogram(values):
    lo,hi=min(values),max(values); width=(hi-lo)/BINS or 1.0
    counts=[0]*BINS
    for v in values: counts[min(int((v-lo)/width),BINS-1)]+=1
    return [{'from':lo+i*width,'to':lo+(i+1)*width,'count':c} for i,c in enumerate(counts)]

def setup(ctx):
    query=ctx.require('data.query')
    @ctx.router.get('/summary')
    def summary():
        ys=[r['y'] for r in query()]
        if not ys: return {'count':0,'mean_y':None,'min_y':None,'max_y':None,'stdev_y':None,'histogram':[]}
        return {'count':len(ys),'mean_y':mean(ys),'min_y':min(ys),'max_y':max(ys),'stdev_y':pstdev(ys),'histogram':histogram(ys)}

def module(): return Module('report','Reporting','leaf','data',('data.query',),assets=Path(__file__).parent/'static',setup=setup,icon='report')
