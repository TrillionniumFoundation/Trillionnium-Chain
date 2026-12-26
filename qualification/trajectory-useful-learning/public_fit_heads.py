"""Compare aggregate scope only. Does not reconstruct historical refs from digests."""
import json
from public_transport_source import HERE, digest, require


RECORDS = {
    243:("public_fit_overlap_inventory.json","65b4d9bda0bd9402933aff57c521cebfa5133cf32ac3af73743c7f2478c3d8eb"),
    289:("public_fit_heads_289.json","339d0915d003f9a3ac4e031c9745f003be2aab4b3955293ab1e2b5074e7d768b"),
    293:("public_fit_heads_293.json","b6aec6a4333901282e5b776a2899151caaee9a43ed64a7fb578ce8d7d857c987"),
    311:("public_fit_heads_311.json","38a31339f384e583369b451606e5d6dc0fc1339ea52f886279cdf37cffd814b0"),
}


def compare():
    snapshots = {}
    official = None
    checker = digest((HERE/"public_fit_overlap_inventory.py").read_bytes())
    for n,(file,expected) in RECORDS.items():
        raw = (HERE/file).read_bytes()
        require(digest(raw)==expected,"unregistered branch scan")
        r = json.loads(raw)
        require(r["refs"]==n and r["program"]==checker and not r["missing_inventory_or_crates"]
                and not r["conflicted_class_paths"] and not r["opened_candidate_rust_files"],"scope")
        current = {k:sorted(v["object_counts"]) for k,v in r["official"].items()}
        require(len(current)==3 and all(len(ids)==1 for ids in current.values()) and
                all(v["branches"]==n and list(v["object_counts"].values())==[n]
                    for v in r["official"].values()),"official evidence split")
        if official is None:
            official = current
        require(official==current,"official change")
        require(sum(r["inventory_versions"].values())==sum(r["new_paths_per_ref"].values())==n,
                "count drift")
        u = r["union"]
        require(u["new_paths"]==sum(u["new_paths_by_class"].values()),"source classes")
        require(u["new_path_blob_distinct_upper"]<=u["new_paths"]-u["paths_with_only_old_blobs"],
                "reused upper bound")
        snapshots[n] = dict(paths=u["new_paths"],blobs=u["unique_blobs"],
                            maximum=max(map(int,r["new_paths_per_ref"])),changed=r["old_paths_modified"],
                            upper=u["new_path_blob_distinct_upper"])
    return snapshots


if __name__=="__main__":
    print(json.dumps(compare(),sort_keys=True))
