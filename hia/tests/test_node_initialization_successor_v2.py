"""Strict v2 reviewed-source transition controls; no runtime qualification."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from hia.platform.node_initialization_successor_v2 import rebind as r


def raw(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def sample_review():
    return {"schema":r.REVIEW_SCHEMA,"base_commit":r.PARENT,
            "modified":{name:{"before":r.identity(b"old"),"after":r.identity(b"new")}
                        for name in (r.REGISTRY,r.PQ,r.PLAN)},
            "added":{r.SELF:r.identity(b"new source")}}


class SuccessorV2Tests(unittest.TestCase):
    def test_exact_review_scope_and_external_identity(self):
        review=sample_review()
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"review.json"
            def check(value, digest=None):
                data=raw(value);p.write_bytes(data)
                return r.review_contract(p,digest or hashlib.sha256(data).hexdigest())
            check(review)
            with self.assertRaises(ValueError):check(review,"0"*64)
            for name in ("trillionnium/crates/trnm-pon-node/src/store.rs",
                         "hia/components.json","hia/tools/toolchain.py",
                         "config/hia-migration-v1.json",r.PRIOR_REPORT,
                         r.predecessor.SELF,"scripts/project-preflight.sh"):
                bad=copy.deepcopy(review);bad["modified"][name]={"before":r.identity(b"a"),"after":r.identity(b"b")}
                with self.subTest(name=name),self.assertRaises(ValueError):check(bad)
            for name in (*r.prior.GENERATED,r.PRIOR_REVIEW,r.predecessor.SELF,
                         "hia/platform/node_initialization_current_v1/extra.py",
                         "hia/platform/node_init_schema_validation_v1/extra.py",
                         "hia/qualification/node-init-successor-rebind-v2/review.json",
                         "hia/tests/../evil.py","hia/tests/a\nb.py"):
                bad=copy.deepcopy(review);bad["added"][name]=r.identity(b"cycle")
                with self.subTest(name=name),self.assertRaises(ValueError):check(bad)
            bad=copy.deepcopy(review);bad["base_commit"]=r.predecessor.PARENT
            with self.assertRaises(ValueError):check(bad)
            p.unlink(); target=Path(temp)/"actual.json";target.write_bytes(raw(review));p.symlink_to(target)
            with self.assertRaises(ValueError):r.review_contract(p,hashlib.sha256(raw(review)).hexdigest())

    def test_pq_current_transition_preserves_every_unreviewed_pin_and_history(self):
        review=sample_review()
        old={"schema":"trnm-pq-cross-branch-corpus-v1","historical":{"keep":True},
             "required_paths":[r.REGISTRY,r.PLAN],
             "pinned_blobs":{**{f"old/{i}":"0"*40 for i in range(3754)},
                             r.REGISTRY:r.git_blob(b"old"),r.PLAN:r.git_blob(b"old")}}
        old_raw=raw(old);new=copy.deepcopy(old)
        changed={n:{"previous":r.full_identity(b"old"),"current":r.full_identity(b"new")} for n in (r.REGISTRY,r.PLAN)}
        for n in changed:new["pinned_blobs"][n]=r.git_blob(b"new")
        new[r.PQ_TRANSITION]={"schema":"trnm-pq-reviewed-current-source-transition-v1",
            "previous_source_commit":r.PARENT,"previous_corpus":r.full_identity(old_raw),
            "current_pinned_blob_changes":changed,"unchanged_pinned_blob_count":3754,
            "required_path_count":2,"prior_source_records_are_current_acceptance":False,
            "cryptographic_acceptance":False,"production_activation":False,
            "whole_chain_native_qualification":False,"scope":"source only"}
        caps={n:(b"new",None) for n in changed}
        r.validate_pq(old_raw,raw(new),review,caps)
        for mutate in (
                lambda x:x["historical"].update(keep=False),
                lambda x:x["pinned_blobs"].update({"old/2":"a"*40}),
                lambda x:x["pinned_blobs"].update({r.REGISTRY:r.git_blob(b"old")}),
                lambda x:x["required_paths"].append("another"),
                lambda x:x[r.PQ_TRANSITION].update(production_activation=True),
                lambda x:x[r.PQ_TRANSITION].update(previous_source_commit=r.predecessor.PARENT),
                lambda x:x[r.PQ_TRANSITION]["current_pinned_blob_changes"][r.REGISTRY]["current"].update(sha256="0"*64)):
            bad=copy.deepcopy(new);mutate(bad)
            with self.assertRaises(ValueError):r.validate_pq(old_raw,raw(bad),review,caps)

    def test_git_source_rejects_changed_bytes_and_mode(self):
        data=b"old"; name="test/file"
        tree={name:("100644","blob",r.git_blob(data))}
        r.git_source(tree,name,(data,(0,0,0o100644)))
        with self.assertRaises(ValueError):r.git_source(tree,name,(b"new",(0,0,0o100644)))
        with self.assertRaises(ValueError):r.git_source(tree,name,(data,(0,0,0o100755)))
        with self.assertRaises(ValueError):r.git_source({name:("120000","blob",r.git_blob(data))},name,(data,(0,0,0o100644)))

if __name__=="__main__":
    unittest.main()
