"""Offline reconstruction of the expected legal sequence and observed cost totals."""
import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parent
MODES = ('Original','Prefix','Pending','Point')
SIZES = [(4,0),(16,0),(64,0),(256,0),(1024,0),(256,32),(64,1)]
GROUPS = ('cold','tx','meta','prefix','pending','future','mutations','retire','temp','epoch','dual_reference')
CLOCKS = ('wall_ns','cpu_ns','cold_ns')


def require(test, reason):
    if not test:
        raise ValueError(reason)


def load(path):
    records = []
    with path.open() as f:
        for row in csv.DictReader(f):
            records.append({k:v if k in ('sqlite','mode','dual') else int(v) for k,v in row.items()})
    return records


def dual_model():
    # Track the number of completed phases for each session. A pending row occupies
    # one phase. An acknowledged row occupies two phases.
    phases = [0, 0, 0]
    snapshots = [phases.copy()]
    comparisons, foreign, full, partial = 0, 0, 0, 0
    for phase in range(128):
        n = phase // 2 + 1
        for session in range(3):
            require(phases[session] == phase, 'sequence order')
            if n in {1,16,17,32,33,64} or n in {2,15,18,31,34,63}:
                partial += int(n in {1,16,17,32,33,64})
                full += int(n in {2,15,18,31,34,63})
                snapshots.append(phases.copy())
                comparisons += 3  # before the write, tentative result, restored result
            phases[session] += 1
            if n in {19,53} and session == 1:
                foreign += 1
                snapshots.append(phases.copy())
                comparisons += 1
            else:
                comparisons += 2
        if (phase % 2 == 0 and n in {1,17,32,64}) or (phase % 2 and n in {16,18,33}):
            snapshots.append(phases.copy())
            comparisons += 3
    snapshots.append(phases.copy())
    comparisons += 3
    return {
        'comparisons':comparisons, 'prefix_calls':comparisons,
        'scanned_rows':sum((a+1)//2 for state in snapshots for a in state),
        'cold_bodies':sum(min(16,a//2) for state in snapshots for a in state),
        'cold_pending':sum(a%2 for state in snapshots for a in state),
        'foreign_commits':foreign, 'rollbacks':full, 'savepoints':partial,
        'invalidations':foreign+full+partial, 'opens':len(snapshots)-foreign-full-partial,
        'full_scans':len(snapshots),'rebuilds':len(snapshots),
    }


def common(r):
    require(r['sqlite']=='3.54.1' and r['mode'] in MODES, 'build context')
    require(r['total_steps']==sum(r[k] for k in GROUPS), 'VM accounting')
    require(all(r[k]>=0 for k in r if k not in ('mode','dual','sqlite')), 'negative counter')
    require(0<r['cold_ns']<=r['wall_ns'] and r['cpu_ns']>0, 'clock sample')
    require(r['main_bytes']>0 and r['statements']>0, 'empty data')


def validate(rows):
    require(len(rows)==3+len(SIZES)*16,'matrix size')
    oracle=dual_model()
    for j,mode in enumerate(MODES[1:]):
        r=rows[j]
        common(r)
        require((r['mode'],r['dual'],r['repeat'],r['sessions'],r['n'],r['reopen_every'])==
                (mode,'true',0,3,64,0), 'dual ordering')
        require(all(r[k]==v for k,v in oracle.items()), 'rollback or rebuild schedule')
        require(r['dual_reference']>0, 'missing dual calculation')
    i=3
    for n,every in SIZES:
        snapshots=[0]+(list(range(every,n,every)) if every else [])+[n]
        sizes=set()
        for rep in range(1,5):
            for offset in range(4):
                mode=MODES[(offset+rep-1)%4]
                r=rows[i]
                i+=1
                common(r)
                require((r['mode'],r['dual'],r['repeat'],r['sessions'],r['n'],r['reopen_every'])==
                        (mode,'false',rep,1,n,every),'rotating case order')
                sizes.add(r['main_bytes'])
                require(r['opens']==r['full_scans']==len(snapshots) and
                        r['scanned_rows']==sum(snapshots) and
                        r['cold_bodies']==sum(min(16,a) for a in snapshots),'reopen accounting')
                require(all(r[k]==0 for k in ['dual_reference','comparisons','foreign_commits',
                            'rollbacks','savepoints','invalidations','cold_pending']),'mixed controls')
                require((r['retire']>0)==(n>16),'retirement threshold')
                if mode=='Original':
                    require(r['prefix_calls']==2*n+1 and r['prefix']>0 and
                            r['rebuilds']==r['temp']==r['epoch']==0,'reference path')
                else:
                    require(r['prefix_calls']==r['prefix']==0 and r['temp']>0 and r['epoch']>0 and
                            r['rebuilds']==r['opens'],'cache path')
        require(len(sizes)==1, 'different main-file lengths')


def analyse(*series):
    for rows in series:
        validate(rows)
    results=[]
    for n,every in SIZES:
        for mode in MODES:
            group=[r for rows in series for r in rows if r['dual']=='false' and
                   (r['n'],r['reopen_every'],r['mode'])==(n,every,mode)]
            fixed={k:v for k,v in group[0].items() if k not in (*CLOCKS,'repeat')}
            require(all(all(r[k]==v for k,v in fixed.items()) for r in group),'unstable SQL counter')
            metrics={'n':n,'reopen_every':every,'mode':mode,'observations':len(group),
                     'vm_steps':fixed['total_steps'],'cold_steps':fixed['cold'],
                     'statements':fixed['statements'],'main_bytes':fixed['main_bytes']}
            for k in CLOCKS:
                samples=[r[k] for r in group]
                metrics[k.removesuffix('_ns')+'_median_ms']=round(statistics.median(samples)/1e6,3)
                if k!='cold_ns':
                    metrics[k.removesuffix('_ns')+'_range_ms']=[round(a/1e6,3) for a in (min(samples),max(samples))]
            results.append(metrics)
    return {'dual_per_variant_per_series':dual_model(),'groups':results}


def check_source(base):
    src=json.loads((ROOT/'source.json').read_text())
    require(src['commit']=='660e56ddb933c9a30740599d86ea932d07dc6f5e','commit pin')
    for name,expected in src['files'].items():
        raw=(base/name).read_bytes()
        require(hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==expected['git_blob'] and
                hashlib.sha256(raw).hexdigest()==expected['sha256'],name)
    code=(ROOT/'upstream.rs').read_text().splitlines()[1:]
    store=(base/'trillionnium/crates/trnm-pon-node/src/store.rs').read_text().splitlines()
    need=[]
    for name,line in src['lines'].items():
        query=store[line-1].strip().removesuffix(',')
        if name.startswith('DDL'):
            query='"'+query+'"'
        need.append(f'pub const {name}: &str = {query};')
    require(need==code,'exact SQL declarations')


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--source':
        check_source(Path(sys.argv[2]))
        print('PASS. Pinned source blobs and all selected SQL statements match.')
    elif len(sys.argv)>1:
        print(json.dumps(analyse(*(load(Path(x)) for x in sys.argv[1:])),indent=2))
    else:
        metadata=json.loads((ROOT/'build.json').read_text())
        for name in ('experiment.rs','upstream.rs'):
            require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==metadata['sha256'][name],name)
        receipt=json.loads((ROOT/'receipt.json').read_text())
        require(receipt['binary_sha256']==metadata['binary_sha256'] and
                receipt['source_commit']==json.loads((ROOT/'source.json').read_text())['commit'],
                'binary or source identity')
        require([r['filename'] for r in receipt['series']]==['runs.csv','repeat.csv'],'run order')
        for series in receipt['series']:
            require(series['exit']==0 and series['sha256']==
                    hashlib.sha256((ROOT/series['filename']).read_bytes()).hexdigest(),'run receipt')
        observed=analyse(load(ROOT/'runs.csv'),load(ROOT/'repeat.csv'))
        require(observed==json.loads((ROOT/'summary.json').read_text()),'stale summary')
        print('PASS. Two complete series with 224 measured runs and six separate paired runs.')
