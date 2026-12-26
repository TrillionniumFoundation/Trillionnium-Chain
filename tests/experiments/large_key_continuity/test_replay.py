"""Independent checks of this offline replay tool. These tests are not added to Rust results."""
import copy,json,unittest,random
from pathlib import Path
from replay import Frontier,hash_parts,canonical,decode_value,require_capacity
BASE=Path(__file__).resolve().parent
def plain_root(items):
    # Separate bottom-up implementation. No cached reduced subtrees.
    rows={int.from_bytes(hash_parts(b'state-key',k.encode()),'big'):hash_parts(b'state-leaf',k.encode(),v) for k,v in items.items()}
    assert len(rows)==len(items)
    empty=hash_parts(b'state-empty')
    for _ in range(256):
        parents={k//2 for k in rows}
        rows={k:hash_parts(b'state-node',rows.get(2*k,empty),rows.get(2*k+1,empty)) for k in parents}
        empty=hash_parts(b'state-node',empty,empty)
    return rows.get(0,empty)
class ReplayChecks(unittest.TestCase):
    def test_empty_and_constant(self):
        for count in (0,1,13):
            fixed={f'row-{i}':canonical(i) for i in range(count)}
            self.assertEqual(Frontier(fixed,set()).root(),plain_root(fixed))
    def test_null_value_is_distinct_from_absence(self):
        trie=Frontier({}, {'x'})
        baseline=trie.root()
        trie.set('x',decode_value('null'))
        self.assertEqual(trie.root(),plain_root({'x':b'null'}))
        self.assertNotEqual(trie.root(),baseline)
        trie.set('x',decode_value(None))
        self.assertEqual(trie.root(),baseline)
    def test_static_rows_cannot_be_changed(self):
        trie=Frontier({'frozen':b'0'},{'mutable'})
        with self.assertRaises(KeyError):trie.set('frozen',b'1')
        with self.assertRaises(AssertionError):Frontier({'immutable':b'0'},{'immutable'})
    def test_serialized_values_keep_original_grammar(self):
        self.assertEqual(decode_value('{"a":0,"b":1}'),b'{"a":0,"b":1}')
        with self.assertRaises(AssertionError):decode_value('{"b":1,"a":0}')
    def test_deterministic_mixed_updates_against_independent_full_traversal(self):
        rng=random.Random(65536)
        original={f'keep{i}':canonical(i) for i in range(11)}
        dynamic=['account:abc','reward:τ','meta:issued','quota:xyz','x','']
        tree=Frontier(original,set(dynamic))
        state=dict(original)
        for _ in range(32):
            k=rng.choice(dynamic)
            value=rng.choice([None,b'false',b'null',canonical('value'),canonical({'nonce':7})])
            tree.set(k,value)
            if value is None:state.pop(k,None)
            else:state[k]=value
            self.assertEqual(tree.root(),plain_root(state))
    def test_ancestry_overlay_distinguishes_source_deletion_and_later_insert_removal(self):
        from online import update_overlay
        seed={'preexisting':b'7'}
        changes={}
        update_overlay(changes,seed,'new',b'1')
        update_overlay(changes,seed,'preexisting',None)
        prior=dict(changes)
        update_overlay(changes,seed,'new',None)
        self.assertEqual(changes,{'preexisting':None})
        self.assertEqual(prior,{'new':b'1','preexisting':None})
    def test_dynamic_insert_remove_and_branching_without_key_hints(self):
        from online import Tree
        reference={'zero':b'null','account:z':b'7'}
        tree=Tree()
        original=tree.build(reference)
        branch=dict(reference)
        for index in range(12):
            current=dict(branch)
            current['row-'+str(index)]=canonical(index)
            if index%3==2:current.pop('row-'+str(index-1))
            before_root=plain_root(branch)
            previous=original if index==0 else head
            head,changes,count=tree.compare_complete(previous,branch,current)
            self.assertEqual(count,len(branch.keys()|current.keys()))
            self.assertEqual(tree.finish(previous),before_root)
            self.assertEqual(tree.finish(head),plain_root(current))
            branch=current
        fork={'account:z':b'8','brand-new':canonical({'b':2})}
        rival,changes,count=tree.compare_complete(original,reference,fork)
        self.assertEqual(tree.finish(rival),plain_root(fork))
        self.assertEqual(tree.finish(original),plain_root(reference))
    def test_dynamic_zero_one_many_versions(self):
        from online import Tree
        tree=Tree()
        versions=[{}, {'a':b'null'}, {'a':b'0','b':b'1'}, {'b':b'1'}, {}]
        head=tree.build(versions[0])
        for a,b in zip(versions,versions[1:]):
            head,changes,count=tree.compare_complete(head,a,b)
            self.assertEqual(tree.finish(head),plain_root(b))
    def test_dynamic_previous_version_retains_root_if_update_refused(self):
        from online import Tree
        tree=Tree()
        one={'account:example':b'0'}
        original=tree.build(one)
        with self.assertRaises(AssertionError):tree.change(original,'account:example',b'1',b'7')
        with self.assertRaises(AssertionError):tree.compare_complete(original,one,{'a':b'0'*4097})
        self.assertEqual(tree.finish(original),plain_root(one))
    def test_path_prefix_count_is_identical_to_direct_enumeration(self):
        from work_counts import full_internal
        for paths in [[],[0],[0,1],[1,2,3,4],list(range(20)),[0,1<<255,(1<<256)-1]]:
            counted=len({(depth,p>>(256-depth)) for p in paths for depth in range(256)})
            self.assertEqual(full_internal(paths),counted)
    def test_bad_receipt_and_uncovered_reward_row(self):
        rec=json.loads((BASE/'snapshots'/'retry-2.json').read_text())
        view={k:canonical(v) for k,v in rec['genesis_seed'].items()}
        for key,before,after in rec['blocks'][1]['deltas']:view[key]=decode_value(after)
        reward=next(k for k in view if k.startswith('reward:'))
        owner='account:'+json.loads(view[reward])['owner']
        self.assertEqual(require_capacity(2,view,65506,1,owner)['unreserved_keys'],0)
        state=dict(view)
        state['meta:issued']=b'40000000'
        with self.assertRaises(AssertionError):require_capacity(2,state,65506,1,owner)
        view.pop(reward)
        with self.assertRaises(AssertionError):require_capacity(2,view,65506,1,owner)
if __name__=='__main__':unittest.main()
