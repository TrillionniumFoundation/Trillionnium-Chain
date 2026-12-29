"""One verified page at a time, one prefetched response. Historical timing model only."""
import json,sys,zipfile
from pathlib import Path
from replay_ci import require,base,digest

def finish(fetch,replay):
    # d_i = max(d_{i-1}, f_i) + p_i
    # With one slot free once replay begins, f_i = (d_{i-1} - p_{i-1}) + t_i.
    require(len(fetch)==len(replay)>0,'length')
    clock=fetch[0]
    for i in range(1,len(fetch)):
        clock+=max(replay[i-1],fetch[i])
    two=clock+replay[-1]
    serial=sum(fetch)+sum(replay)
    gain=sum(min(a,b) for a,b in zip(replay[:-1],fetch[1:],strict=True))
    require(serial-two==gain and 0<=gain<=sum(fetch[1:]),'overlap identity')
    return dict(serial_ns=serial,two_stage_ns=two,saved_ns=gain)
def calculate(folder):
    fixed=json.loads((base/'summary.json').read_text())
    outputs=[]
    ids={r['id']:r for r in json.loads((base/'inputs.json').read_text())}
    for n in fixed['native']:
        path=folder/(str(n['id'])+'.zip')
        require('sha256:'+digest(path)==ids[n['id']]['digest'],'zip')
        with zipfile.ZipFile(path) as z:
            r=json.loads(z.read('from-zero-native/confirmation/report.json'))
        for p,q in zip(r['phases'],n['phases'],strict=True):
            rec={'id':n['id'],'mode':p['mode'],'confirmed':q['confirmed']}
            outputs.append(rec)
            if not q['confirmed']:
                rec.update(lookahead=None,reason='censored at four seconds')
                continue
            f=[];v=[];sizes=[]
            cursor=r['genesis']
            req=p['honest_history']
            tip=req[0]['request']['tip']
            for i,(x,y) in enumerate(zip(req,p['independent_history_page_replay'],strict=True)):
                value=x['response']['value']
                require(value['tip']==x['request']['tip']==tip and value['after']==x['request']['after']==cursor==y['prior_after'],'cursor')
                require(value['complete']==(i==len(req)-1) and y['replay_accepted'],'page')
                require(value['next']==y['next_after'] and value['packets']==r['signed_honest_packets'][i:i+1],'packet')
                f.append(x['ended_ns']-x['started_ns'])
                v.append(y['replay_wall_ns'])
                sizes.append(sum(len(bytes.fromhex(packet)) for packet in value['packets']))
                cursor=y['next_after']
            require(cursor==tip and len(f)==7,'completion')
            m=finish(f,v)
            require(m['serial_ns']<=q['latency_ns'],'span')
            rec.update(fetch_ns=f,replay_ns=v,packet_bytes=sizes,lookahead=m,
                       latency_saving_ppm=m['saved_ns']*10**6//q['latency_ns'])
    return outputs
if __name__=='__main__':print(json.dumps(calculate(Path(sys.argv[1])),sort_keys=True,indent=2))
