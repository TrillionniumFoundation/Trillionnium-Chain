#!/usr/bin/env python3
"""Fixed synthetic checks, with no product, network or model authority."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,os,platform,random,sys,time
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
HERE=Path(__file__).resolve().parent
SEED=202612210301
COUNT=128
GRID=[F(0),F(1,8),F(1,4),F(1,2),F(3,4),F(1)]
def choose(a,c,zero,one):
    candidates=[zero,one]
    if c>zero and zero<a/(2*c)<one:candidates.append(a/(2*c))
    return max(candidates,key=lambda t:(a*t-c*t*t,-t))
def qloss(h,b,x):
    return sum(x[i]*h[i][j]*x[j] for i in range(len(x)) for j in range(len(x)))/2+sum(v*y for v,y in zip(b,x))
def evaluate(old,stale,interaction,kappas,gain,exact):
    zero,one=(F(0),F(1)) if exact else (0.,1.)
    full=sum(old)-stale-interaction
    arms={'full':{'scale':one,'bound':full,'gain':gain(one)}}
    formulas={};failures=[];checks=[]
    tol=lambda actual,bound,k: zero if exact else 2e-11*(1+abs(actual)+abs(bound)+abs(sum(old))+stale+interaction+abs(k))
    for name,kappa in kappas.items():
        k=sum(kappa);a=sum(old)-stale+k/2;c=interaction+k/2
        t=choose(a,c,zero,one);value=a*t-c*t*t
        formulas[name]={'a':a,'c':c,'kappa_sum':k}
        arms[name]={'scale':t,'bound':value,'gain':gain(t)}
        eps=tol(gain(t),value,k)
        if abs(a-c-full)>eps:failures.append(name+': endpoint identity')
        if value+eps<max(full,zero):failures.append(name+': endpoint maximization')
    grid=GRID if exact else [float(v) for v in GRID]
    for t in sorted(set(grid+[arms['general']['scale'],arms['directional']['scale']])):
        actual=gain(t);bounds={name:f['a']*t-f['c']*t*t for name,f in formulas.items()}
        for name,value in bounds.items():
            eps=tol(actual,value,formulas[name]['kappa_sum'])
            if value-actual>eps:failures.append(name+': lower bound')
            if value-arms[name]['bound']>eps:failures.append(name+': maximization')
        if bounds['general']-bounds['directional']>tol(actual,bounds['directional'],formulas['directional']['kappa_sum']):failures.append('curvature monotonicity')
        checks.append({'scale':t,'gain':actual,'bounds':bounds})
    eta=F(0) if exact else 1e-9
    for name,arm in arms.items():
        arm['accepted']=arm['bound']>eta
        if arm['accepted'] and arm['gain']<=0:failures.append(name+': accepted nonpositive gain')
    return {'formulas':formulas,'arms':arms,'grid':checks,'failures':failures}
def encode(v):
    if isinstance(v,F):return str(v)
    if isinstance(v,dict):return {k:encode(w) for k,w in v.items()}
    if isinstance(v,list):return [encode(w) for w in v]
    return v
def exact_case(h,b,w,parents,updates,category,case_id):
    n=len(w);loss=lambda x:qloss(h,b,x)
    total=[sum(u[j] for u in updates) for j in range(n)]
    gain=lambda t:loss(w)-loss([w[j]+t*total[j] for j in range(n)])
    old=[loss(v)-loss([v[j]+u[j] for j in range(n)]) for v,u in zip(parents,updates)]
    stale=sum(abs(u[i])*sum(abs(h[i][j])*abs(w[j]-v[j]) for j in range(n)) for i,(v,u) in enumerate(zip(parents,updates)))
    interaction=sum(abs(h[i][j]*updates[i][i]*updates[j][j]) for i in range(n) for j in range(i+1,n))
    kappas={'general':[-abs(h[i][i])*updates[i][i]**2 for i in range(n)],'directional':[h[i][i]*updates[i][i]**2 for i in range(n)]}
    return encode({'category':category,'case_id':case_id,'inputs':{'h':h,'b':b,'w':w,'parents':parents,'updates':updates},'constants':{'old_gains':old,'stale':stale,'interaction':interaction,'kappas':kappas},**evaluate(old,stale,interaction,kappas,gain,True)})
def exact_cases():
    fixtures=[exact_case([[F(2),F(2)],[F(2),F(2)]],[F(-2),F(-2)],[F(0),F(0)],[[F(0),F(0)],[F(0),F(0)]],[[F(3,2),F(0)],[F(0),F(3,2)]],'analytic_interaction',0),exact_case([[F(1)]],[F(0)],[F(-1)],[[F(1)]],[[F(-1)]],'analytic_stale',1),exact_case([[F(-1)]],[F(0)],[F(0)],[[F(0)]],[[F(1)]],'analytic_negative_curvature',2)]
    for row,(t,v) in zip(fixtures,[(F(1,3),F(1)),(F(0),F(0)),(F(1),F(1,2))]):
        arm=row['arms']['directional']
        if (F(arm['scale']),F(arm['bound']),F(arm['gain']))!=(t,v,v):row['failures'].append('analytic fixture')
    rng=random.Random(SEED);rows=[];n=4
    for category in ['convex_quadratic','indefinite_quadratic']:
        for case_id in range(COUNT):
            if category=='convex_quadratic':
                a=[[rng.randint(-3,3) for _ in range(n)] for _ in range(n)]
                h=[[F(sum(a[k][i]*a[k][j] for k in range(n))+(i==j)) for j in range(n)] for i in range(n)]
            else:
                h=[[F(0) for _ in range(n)] for _ in range(n)]
                for i in range(n):
                    for j in range(i,n):h[i][j]=h[j][i]=F(rng.randint(-4,4),2)
                h[0][0]=abs(h[0][0])+1;h[1][1]=-abs(h[1][1])-1
            b=[F(rng.randint(-3,3),2) for _ in range(n)];w=[F(rng.randint(-4,4),2) for _ in range(n)]
            scale=[F(0),F(1,4),F(1)][case_id%3]
            parents=[[w[j]+scale*F(rng.randint(-4,4),2) for j in range(n)] for _ in range(n)]
            updates=[]
            for i,v in enumerate(parents):
                g=b[i]+sum(h[i][j]*v[j] for j in range(n));u=[F(0) for _ in range(n)]
                u[i]=-g/(1+sum(abs(x) for x in h[i]))*rng.choice([F(1,2),F(1),F(3,2)]);updates.append(u)
            rows.append(exact_case(h,b,w,parents,updates,category,case_id))
    return fixtures,rows

def nonlinear_cases():
    import numpy as np
    rng=np.random.default_rng(SEED+1);rows=[]
    q,width,n=4,2,8;sl=[slice(i*width,(i+1)*width) for i in range(q)];coeff=np.array([.3,-.6,.4,-.8,.2,-.5])
    for case_id in range(COUNT):
        a=rng.normal(size=(10,n))/math.sqrt(n);b=rng.normal(size=10);c=rng.normal(size=(6,n))/math.sqrt(n);h=a.T@a+.05*np.eye(n)
        def loss(x):
            r=a@x-b;z=c@x
            return float(.5*r@r+.025*x@x+np.sum(coeff*(np.logaddexp(z,-z)-math.log(2))))
        def grad(x):return h@x-a.T@b+c.T@(coeff*np.tanh(c@x))
        m=np.empty((q,q))
        for i in range(q):
            for j in range(q):m[i,j]=np.linalg.norm(h[sl[i],sl[j]],ord=2)+sum(abs(v)*np.linalg.norm(row[sl[i]])*np.linalg.norm(row[sl[j]]) for v,row in zip(coeff,c))
        w=rng.normal(size=n);scale=[0.,.1,.5,1.][case_id%4];parents=[w+scale*rng.normal(size=n) for _ in range(q)];updates=[]
        for i,v in enumerate(parents):
            u=np.zeros(n);u[sl[i]]=-[.2,.8,1.4][case_id%3]*grad(v)[sl[i]]/m[i,i];updates.append(u)
        lengths=[float(np.linalg.norm(u)) for u in updates];old=[loss(v)-loss(v+u) for v,u in zip(parents,updates)]
        stale=float(sum(lengths[i]*sum(m[i,j]*np.linalg.norm(w[sl[j]]-parents[i][sl[j]]) for j in range(q)) for i in range(q)))
        interaction=float(sum(m[i,j]*lengths[i]*lengths[j] for i in range(q) for j in range(i+1,q)))
        kappas={'general':[float(-m[i,i]*lengths[i]**2) for i in range(q)],'directional':[float(u@h@u+sum(min(v,0.)*z*z for v,z in zip(coeff,c@u))) for u in updates]}
        gain=lambda t:loss(w)-loss(w+t*sum(updates))
        rows.append({'category':'signed_logcosh','case_id':case_id,'inputs':{'a':a.tolist(),'b':b.tolist(),'c':c.tolist(),'coeff':coeff.tolist(),'w':w.tolist(),'parents':[v.tolist() for v in parents],'updates':[u.tolist() for u in updates]},'constants':{'old_gains':old,'stale':stale,'interaction':interaction,'kappas':kappas,'hessian_block_bounds':m.tolist()},**evaluate(old,stale,interaction,kappas,gain,False)})
    return rows,np.__version__
def summarize(rows):
    number=F if rows[0]['category']!='signed_logcosh' else float
    result={'cases':len(rows),'failures':sum(len(r['failures']) for r in rows)}
    for name in ['full','general','directional']:
        accepted=[r for r in rows if r['arms'][name]['accepted']]
        result[name]={'accepted':len(accepted),'accepted_nonpositive_gain':sum(number(r['arms'][name]['gain'])<=0 for r in accepted),'newly_accepted_relative_full':sum(not r['arms']['full']['accepted'] for r in accepted),'interior_scale_accepted':sum(0<number(r['arms'][name]['scale'])<1 for r in accepted),'actual_gain_less_than_full_among_accepted':sum(number(r['arms'][name]['gain'])<number(r['arms']['full']['gain']) for r in accepted),'actual_gain_greater_than_full_among_accepted':sum(number(r['arms'][name]['gain'])>number(r['arms']['full']['gain']) for r in accepted),'sum_actual_gain_accepted_descriptive':float(sum(number(r['arms'][name]['gain']) for r in accepted))}
    return result

def main():
    start=time.perf_counter();fixtures,exact=exact_cases();nonlinear,np_version=nonlinear_cases()
    categories={name:[r for r in exact+nonlinear if r['category']==name] for name in ['convex_quadratic','indefinite_quadratic','signed_logcosh']}
    failures=sum(len(r['failures']) for r in fixtures+exact+nonlinear)
    counts={'analytic_exact':len(fixtures),'convex_quadratic_exact':len(categories['convex_quadratic']),'indefinite_quadratic_exact':len(categories['indefinite_quadratic']),'signed_logcosh_nonlinear':len(nonlinear)}
    if counts!=json.loads((HERE/'preregister.json').read_text())['cases']:failures+=1
    result={'schema':'cell-uniform-scale-synthetic-v1','seed':SEED,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'preregister_sha256':hashlib.sha256((HERE/'preregister.json').read_bytes()).hexdigest(),'counts':counts,'violations':failures,'summaries':{k:summarize(v) for k,v in categories.items()},'fixtures':fixtures,'exact_cases':exact,'nonlinear_cases':nonlinear,'environment':{'python':sys.version,'numpy':np_version,'platform':platform.platform(),'device':'local CPU','blas_threads_requested':os.environ.get('OPENBLAS_NUM_THREADS')},'elapsed_seconds':time.perf_counter()-start,'scope':'synthetic conditional checks; not real model efficacy, probabilities or production integration'}
    data=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False).encode();(HERE/'uniform_scale_result.json').write_bytes(data)
    print(json.dumps({k:result[k] for k in ['schema','counts','violations','summaries','elapsed_seconds']}))
    print(json.dumps({'file':'uniform_scale_result.json','bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}))
    return 1 if failures else 0
if __name__=='__main__':raise SystemExit(main())
