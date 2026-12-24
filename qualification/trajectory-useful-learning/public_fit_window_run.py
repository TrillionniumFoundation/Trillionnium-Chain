"""Historical reconstruction and synthetic window refusal study. No candidate inference."""
from dataclasses import replace
import json

import public_fit_window as w
import public_fit_window_archive as archive
from public_native_fit import HERE,require,unique
from public_native_fit_run import sha


PLAN = "96d8ea869871aebcff590acd0ba41740777f66ad"
PROTOCOL = "1d4600904dd18409ff5dccbe63aca3b50a558bc84a41ccb8387f7282c06565e8"


def pins():
    require(sha(HERE/"public_fit_window_protocol.md")==PROTOCOL,"wrong protocol")
    return {p:sha(HERE/p) for p in ("public_fit_window.py","public_fit_window_archive.py",
        "public_fit_window_run.py","public_fit_capacity_sources.py","public_native_fit.py",
        "useful_learning_gate.py",*(f"public_inputs_v{i}.py" for i in range(1,6)))}


def bindings():
    lock = json.loads(archive.quality.LOCK.read_bytes(),object_pairs_hook=unique)
    require(sha(archive.quality.LOCK)==archive.quality.SEALED,"training lock")
    return (lock["candidate"],lock["control_artifacts"][lock["chosen"]],
            w.digest("old-control",[lock["original_bundle"],lock["original_chosen"]]),
            lock["partitions"]["train"]["tasks_digest"],
            w.digest("policy",[PROTOCOL,archive.quality.SEALED,archive.CAPACITY,
                               ["evaluation_a","evaluation_b","consumer"],"round-robin",80]))


def refusal(fn,*args,**kwargs):
    try:
        fn(*args,**kwargs)
    except ValueError as exc:
        return str(exc)
    raise ValueError("unexpected structural acceptance")


def aliases(real,values):
    path,body,snippet,_ = values
    seen = {key for _,key in real.records}
    fake = "demo/sandbox/src/renamed.rs"
    version = "d"*40

    def probe(where,data):
        return refusal(w.exclude,real,seen,w.file_marks(version,where,data))

    [row] = list(w.pieces(version,fake,snippet))
    reverse = ("+ "+" ".join(reversed(row[2]))+" +"*50).encode()
    return dict(same_path=probe(path,body),renamed=probe(fake,body),
                changed_spacing=probe(fake,b"// synthetic control\n  "+snippet+b"\n"),
                same_words=probe(fake,snippet+b" ++"),same_counts=probe(fake,reverse),
                old_asset=refusal(w.exclude,real,seen,[("origin",min(real.old_raw))]))


def fixture():
    """Ephemeral unit test records. The demo path does not exist on disk."""
    sample = w.Archive(frozenset(),frozenset(),frozenset(),frozenset(),(),
                       (("demo/sandbox/src/","M00"),),True)
    plan = w.Window(bindings(),sample.root(),100,200,20)
    def make(i):
        body = ("fn demo_"+str(i)+"() { let feature_"+str(i)+" = 1; "+
                "let fixed_synthetic_length = 2; let extra_synthetic_columns = 3; }\n").encode()
        return w.Item(i,100+i,400,"a"*40,w.digest("unit",i),(w.digest("parent",i),),"M00",
                      f"demo/sandbox/src/alias_{i}.rs",body)
    items = tuple(map(make,range(60)))
    cut = w.Cut(w.anchor(plan),w.roster(plan,items),220,(),1)
    return sample,plan,items,cut


def simulation(real):
    test,plan,items,cut = fixture()
    old = w.live_root(cut)
    def call(rows=items,point=cut,registered=cut.plan,current=old,window=plan,book=test):
        return w.review(book,window,rows,point,registered=registered,latest=current)
    positive = call()
    tests = dict(incomplete=refusal(call,items[:-1]),replay=refusal(call,items+(items[0],)),
                 swapped=refusal(call,items[::-1]),
                 new_scope=refusal(call,window=replace(plan,opened=99)))
    for name,changed in (
            ("same_origin",replace(items[0],unit=items[1].unit)),
            ("same_lineage",replace(items[0],lineage=items[1].lineage)),
            ("cross_role",replace(items[0],unit=items[1].lineage[0])),
            ("same_body",replace(items[0],body=items[1].body)),
            ("wrong_module",replace(items[0],module="M10")),
            ("early",replace(items[0],time=99)),("expired",replace(items[0],valid_until=220)),
            ("late",replace(items[0],time=200)),("sequence",replace(items[0],sequence=2))):
        rows = (changed,*items[1:])
        point = replace(cut,roster=w.roster(plan,rows))
        tests[name] = refusal(call,rows,point,current=w.live_root(point))
    second = replace(cut,generation=2,revoked=(items[0].unit,))
    tests["withdrawal"] = refusal(call,point=second,current=w.live_root(second))
    tests["prior_generation"] = refusal(call,current=w.live_root(second))
    tests["self_registered_batch"] = refusal(call,items[::-1],replace(cut,roster=w.roster(plan,items[::-1])))
    covered = frozenset(w.file_marks(items[0].revision,items[0].path,items[0].body))
    for name,book in (("prior_file",replace(test,records=covered)),
                      ("encoded_prior",replace(test,old_encoded=frozenset({w.encode(items[0].unit)}))),
                      ("real_inventory",real),("no_independent_owner",replace(test,synthetic=False))):
        window = replace(plan,blocked=book.root())
        point = replace(cut,plan=w.anchor(window),roster=w.roster(window,items))
        tests[name] = refusal(call,point=point,registered=point.plan,current=w.live_root(point),window=window,book=book)
    # With every witness rolled back, the exact same evidence necessarily replays.
    require(call()==positive,"different replay")
    return dict(structural=positive,rejections=tests,all_witnesses_rolled_back_undetectable=True)


def run():
    programs = pins()
    real,metrics,control = archive.reconstruct()
    checks = aliases(real,control)
    synthetic = simulation(real)
    require(programs==pins(),"scope changed")
    return dict(schema=w.NS,plan=PLAN,protocol=PROTOCOL,programs=programs,training=archive.quality.SEALED,
                prior_inventory=archive.CAPACITY,registry=metrics,alias_controls=checks,simulation=synthetic,
                observed_new_files=0,prior_contents_complete=False,independent_owner=False,real_window_ready=False,
                prospective_predictions=0,authority=False,production=False,payment=False,qualification=False)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
