"""Integer-tick FIFO service model. No network, work generation or release authority."""
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = json.loads((ROOT/'source.json').read_text())
SIZES = (1,16,64,256)
TICKS = 1_000_000
SPACING = SOURCE['observed_limits']['target_spacing_seconds']*TICKS
SKEW = SOURCE['observed_limits']['future_skew_seconds']*TICKS
RATES = (64_000,128_000,1_000_000,10_000_000)
# Scenario knobs, all explicit. They are absent from the production qualification.
PPM = 100
PATH_US = 50_000
LEAD_US = 250_000
LAGS = (250_000,129_000_000)
COLUMNS = ('run','batch','height','packet_bytes','producer_ns','consumer_ns')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def num(v,positive=False):
    require(type(v) is int and v>=int(positive),'nonnegative integer required')
    return v


def ceil_div(x,y):
    return -(-num(x)//num(y,True))


def stretched(ticks,ppm):
    require(num(ppm)<TICKS,'nonpositive clock rate')
    return ceil_div(num(ticks)*TICKS,TICKS-ppm)


def clock_delay(lead,lag,skew,ppm):
    gap=max(0,num(lead)+num(lag)-num(skew))
    return stretched(gap,ppm)


def serial(size,rate):
    return ceil_div(8*num(size,True)*TICKS,num(rate,True))


def delta(x,y,p,e,s,b):
    # A packet train starts with no backlog and obeys the stated burst envelope.
    for v in (x,y,s,b): num(v,True)
    for v in (p,e): num(v)
    if max(x,y)>s:
        return None
    return max(x+p+y+(b-1)*max(x,y),e+b*y)


def min_rate(size,y,p,e,gamma,s,b):
    # Strict feasibility in whole microseconds, including the equality boundary.
    num(size,True)
    num(gamma)
    def ok(x):
        d=delta(x,y,p,e,s,b)
        return d is not None and d+gamma<s
    if not ok(1):
        return None
    low,high=1,s+1
    while high-low>1:
        mid=(low+high)//2
        if ok(mid): low=mid
        else: high=mid
    rate=ceil_div(size*8*TICKS,low)
    require(ok(serial(size,rate)),'rate feasibility')
    require(rate==1 or not ok(serial(size,rate-1)),'rate minimality')
    return rate


def simulate(train):
    net=finish=0
    result=[]
    for t,x,y,p,e in train:
        net=max(net,t)+x
        finish=max(finish,net+p,t+e)+y
        result.append(finish)
    return result


def unroll(train):
    # Direct max over all contiguous service paths, independent of the event loop.
    t,x,y,p,e=zip(*train)
    result=[]
    for i in range(len(t)):
        best=0
        for k in range(i+1):
            suffix=sum(y[k:i+1])
            best=max(best,t[k]+e[k]+suffix)
            for j in range(k+1):
                best=max(best,t[j]+sum(x[j:k+1])+p[k]+suffix)
        result.append(best)
    return result


def finite_check():
    # Three releases. Exhaust all time increments 0..3 satisfying b=2, s=2.
    stages=list(itertools.product((1,2),(1,2),(0,1),(0,3)))
    schedules=traces=0
    for gap1,gap2 in itertools.product(range(4),repeat=2):
        if gap1+gap2<2:
            continue
        t=(0,gap1,gap1+gap2)
        schedules+=1
        for jobs in itertools.product(stages,repeat=3):
            case=[(a,*j) for a,j in zip(t,jobs)]
            actual=simulate(case)
            require(actual==unroll(case),'recurrence versus service paths')
            d=delta(*(max(values) for values in zip(*jobs)),2,2)
            require(all(f<=r+d for r,f in zip(t,actual)),'finite envelope')
            traces+=1
    witnesses=unstable=0
    for x,y,p,e,b in itertools.product(range(1,5),range(1,5),range(4),range(6),range(1,6)):
        s=max(x,y)
        bound=delta(x,y,p,e,s,b)
        train=[(0,x,y,p,e)]*b
        require(simulate(train)[-1]==bound,'tight burst witness')
        witnesses+=1
        if s>1:
            require(delta(x,y,p,e,s-1,b) is None,'overload must stay unbounded')
            unstable+=1
    return {'schedules':schedules,'traces':traces,'path_endpoints':3*traces,
            'attained_burst_bounds':witnesses,'no_uniform_bound_cases':unstable}


def project(replay):
    for name,sha in SOURCE['replay_inputs'].items():
        require(hashlib.sha256((replay/name).read_bytes()).hexdigest()==sha,name)
    path=replay/'observations'
    metadata=json.loads((path/'summary.json').read_text())
    require(metadata['production_activation'] is False and metadata['wan_tps'] is None,'scope')
    output=io.StringIO()
    writer=csv.writer(output,lineterminator='\n')
    writer.writerow(COLUMNS)
    for idx in range(1,6):
        file=path/f'run-{idx}.csv'
        run=metadata['runs'][idx-1]
        require(hashlib.sha256(file.read_bytes()).hexdigest()==run['csv_sha256'],'run digest')
        records=list(csv.DictReader(file.read_text().splitlines()))
        require(len(records)==64,'raw sequence length')
        for batch in SIZES:
            rows=[r for r in records if int(r['batch'])==batch]
            require([int(r['height']) for r in rows]==list(range(1,17)),'height sequence')
            require(run['batches'][str(batch)]['follower_state_equal_after_reopen'] is True,'reopen')
            last=0
            for h,r in enumerate(rows,1):
                require(int(r['submitted'])==(batch if h<=10 else 0),'submitted')
                require(int(r['confirmed'])==(batch if h>=7 else 0),'confirmed')
                producer=sum(int(r[k]) for k in ('sign_ns','make_ns','local_admit_activate_ns'))
                consumer=sum(int(r[k]) for k in ('codec_ns','remote_admit_ns','remote_activate_ns',
                                                'confirmation_and_checks_ns'))
                elapsed=int(r['elapsed_ns'])
                require(elapsed-last>=producer+consumer,'per-row elapsed accounting')
                last=elapsed
                writer.writerow((idx,batch,h,int(r['packet_bytes']),producer,consumer))
    return output.getvalue()


def stages():
    with (ROOT/'stages.csv').open() as stream:
        rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(stream)]
    require(len(rows)==320 and [tuple(r[k] for k in COLUMNS[:3]) for r in rows]==
            list(itertools.product(range(1,6),SIZES,range(1,17))),'stage coverage')
    for r in rows:
        require(0<r['packet_bytes']<=SOURCE['observed_limits']['max_block_bytes'] and
                r['producer_ns']>0 and r['consumer_ns']>0,'stage domain')
    return rows


def assumptions(rows):
    def scenario(ns):
        # Deliberately round up to the next 100 ms bin; this is an assumed ceiling.
        return stretched((ns//100_000_000+1)*100_000,PPM)
    p=max(r['producer_ns'] for r in rows)
    c=max(r['consumer_ns'] for r in rows)
    return {'n':len(rows),'max_packet_bytes':max(r['packet_bytes'] for r in rows),
            'max_producer_ns':p,'max_consumer_ns':c,
            'gamma_us':scenario(p),'y_us':scenario(c)}


def window(batch,rate,lag,burst,rows):
    sample=[r for r in rows if r['batch']==batch]
    a=assumptions(sample)
    x=serial(a['max_packet_bytes'],rate)
    y=a['y_us']
    gamma=a['gamma_us']
    e=clock_delay(LEAD_US,lag,SKEW,PPM)
    d=delta(x,y,PATH_US,e,SPACING,burst)
    requirement=min_rate(a['max_packet_bytes'],y,PATH_US,e,gamma,SPACING,burst)
    waits=[]
    for run in range(1,6):
        one=[r for r in sample if r['run']==run]
        train=[(max(0,i+1-burst)*SPACING,serial(row['packet_bytes'],rate),
                stretched(ceil_div(row['consumer_ns'],1000),PPM),PATH_US,e)
               for i,row in enumerate(one)]
        actual=simulate(train)
        require(actual==unroll(train),'observed-size service trace')
        waits.extend(finish-row[0] for finish,row in zip(actual,train))
    if d is not None:
        require(max(waits)<=d,'proxy trace exceeds declared envelope')
    return {'batch':batch,'rate_bps':rate,'lag_us':lag,'burst':burst,'x_us':x,'y_us':y,
            'clock_wait_us':e,'gamma_us':gamma,'delta_us':d,
            'strict_gap_us':None if d is None else SPACING-d-gamma,
            'minimum_bps_for_strict_gap':requirement,
            'max_finite_proxy_wait_us':max(waits)}


def all_windows():
    rows=stages()
    return [window(b,r,l,k,rows) for b,r,l,k in itertools.product(SIZES,RATES,LAGS,(1,4))]


def matrix():
    output=io.StringIO()
    records=all_windows()
    writer=csv.DictWriter(output,fieldnames=list(records[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue()
