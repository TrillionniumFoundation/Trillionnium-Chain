"""Cross-medium record reconciliation for the original signed-account release run."""
import json
from pathlib import Path
import meter as m
from meter import need,read,HERE

def one(medium,source=None):
    raw=read(HERE/f"record_{medium}.json")
    stats=m.report(raw,source)
    need(stats==read(HERE/f"result_{medium}.json"),"service ledger")
    v=read(HERE/f"root_{medium}.json")
    need(v["result"]=="PASS"and v["schema"]=="independent-native-gsc2-current-root-readback-v1","native reader")
    need(v["git_head_at_execution_as_reported"]=="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"and
         v["git_tree_at_execution_as_reported"]=="61d589a3f3803d3a5d2cf4dde7c6987d912e8c51" and
         v["git_reported_clean_at_execution"] is True,"reported execution identity")
    need(v["native_json_sha256"]==m.sha(m.unpack(raw["exported"])),"export identity")
    need(v["tip"]==stats["tip"] and v["state_root"]==stats["root"] and
         v["height"]==v["generation"]==257,"terminal labels")
    need(v["actual_accounts"]==65537 and v["actual_working_keys"]==25 and v["actual_state_keys"]==65562,"state size")
    need({k for k,flag in v["scope"].items() if flag}=={"actual_sqlite_schema_matches_source_ddl",
         "current_complete_state_root_verified","uses_complete_state"},"reader scope")
    c=v["commitment"]
    need(c["issued"]==40257000==c["account_balance"]+c["reward_balance"]+c["escrow_balance"]and
         c["account_count"]==v["actual_accounts"]and c["working_count"]==v["actual_working_keys"],"complete accounting")
    need(v["historical_65536_key_profile_would_reject"] is True,"profile difference")
    need(stats["medium"]==("tmpfs"if medium=="tmpfs"else"ext2/ext3"),"filesystem")
    u=stats["service"]
    rec=dict(fixture_rate=round(65533*1e9/u["elapsed_ns"],8),excess_vs_180min_ns=u["elapsed_ns"]-10800*10**9,
             io_delta=stats["io_delta"],cpu_fraction=stats["cpu_fraction"],**u)
    return rec,v,stats

def compare(source=None):
    a,old,x=one("tmpfs",source)
    b,new,y=one("disk",source)
    need({k:v for k,v in old.items() if k not in ("database_files","native_json_sha256")}==
         {k:v for k,v in new.items() if k not in ("database_files","native_json_sha256")},"matching logical state")
    need(x["total_post_state_accounts"]==y["total_post_state_accounts"]==8487933,"population sum")
    spans=[]
    for p,q in zip(x["segments"],y["segments"],strict=True):
        check=["height","created","state_sum","active"]
        need(all(p[k]==q[k]for k in check),"matching span")
        spans.append(dict(height=p["height"],wall_ns=q["wall_ns"]-p["wall_ns"],cpu_us=q["cpu_us"]-p["cpu_us"]))
    return dict(tmpfs=a,disk=b,change_by_16_heights=spans,tip=old["tip"],state_root=old["state_root"],
                same_database_bytes=old["database_files"]==new["database_files"],
                same_manifest=old["native_json_sha256"]==new["native_json_sha256"],
                terminal_balance=old["commitment"]["account_balance"],terminal_reward=old["commitment"]["reward_balance"],
                production=False,qualification="HOLD_NO_GO")

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    print(json.dumps(compare(parser.parse_args().source),indent=2,sort_keys=True))
