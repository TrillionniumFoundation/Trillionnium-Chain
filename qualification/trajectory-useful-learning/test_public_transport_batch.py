from dataclasses import replace
from hashlib import sha256
import json
import unittest
import zlib

import numpy as np

import public_transport_batch as b
import public_transport_batch_run as run
import public_transport_native as native
import public_transport_receiver as rx
from public_transport_source import HERE


def alter(block):
    return block[:-1]+bytes((block[-1]^1,))


def examples():
    return [native.compact(native.observations([(bytes(int(i==j) for j in range(64)),i%3)]))
            for i in range(32)]


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.raw = examples()
        self.owners,self.starts = run.make_owners("panel","owner_sum",self.raw,0)
        self.receiver = b.Receiver("panel","owner_sum",len(self.raw))

    def auth(self,step):
        return b.registration("panel","owner_sum",step,self.receiver.previous,self.raw)

    def stage(self,step):
        auth = self.auth(step)
        keys = self.receiver.stage(auth)
        acks = {i:self.owners[i].advance(v) for i,v in auth.commands(len(self.raw)).items()}
        return auth.wire(),acks,[self.owners[k[0]].frame(k) for k in keys]

    def test_grant_is_per_endpoint_and_task(self):
        with self.assertRaises(ValueError):
            b.Owner("panel","owner_sum",0,32,{},self.starts[0],approved=False)
        auth = self.auth(0)
        owner = self.owners[0]
        cmd = auth.commands(32)
        for wrong in (cmd[1],alter(cmd[0]),replace(auth,scope=bytes(32)).commands(32)[0]):
            with self.assertRaises(ValueError):
                owner.advance(wrong)
        owner.advance(cmd[0])
        with self.assertRaises(ValueError):
            owner.frame((1,0))
        with self.assertRaises(ValueError):
            owner.advance(cmd[0])

    def test_control_membership_and_order(self):
        original = self.auth(0)
        first,item = original.entries[0]
        for invalid in (replace(original,previous=b"x"*32),replace(original,scope=b"x"*32),
                        replace(original,entries=original.entries[::-1]),
                        replace(original,entries=original.entries+original.entries[:1]),
                        replace(original,entries=((first,replace(item,mask=1)),)+original.entries[1:]),
                        self.auth(2)):
            with self.assertRaises(ValueError):
                self.receiver.stage(invalid)
        self.receiver.stage(original)
        with self.assertRaises(ValueError):
            self.receiver.stage(original)

    def test_frames_and_acknowledgements_are_exact(self):
        control,acks,fs = self.stage(0)
        for bad in (fs[:-1],fs+[fs[0]],fs[::-1],[fs[0]]+fs[:-1],[alter(fs[0])]+fs[1:]):
            with self.assertRaises(ValueError):
                self.receiver.commit(control,acks,bad)
        with self.assertRaises(ValueError):
            self.receiver.commit(alter(control),acks,fs)
        with self.assertRaises(ValueError):
            self.receiver.commit(control,{**acks,0:acks[1]},fs)
        # An intact but different local contribution also fails with a correct frame checksum.
        wrong = b.compress(self.raw[1::8],True)
        fields = b.FRAME.unpack_from(fs[0])
        body = b.FRAME.pack(*fields[:-1],len(wrong))+wrong
        with self.assertRaises(ValueError):
            self.receiver.commit(control,acks,[body+sha256(body).digest()]+fs[1:])
        self.assertEqual(self.receiver.saved,{})
        self.receiver.commit(control,acks,fs)
        with self.assertRaises(ValueError):
            self.receiver.commit(control,acks,fs)

    def test_withdrawal_closes_before_replacement_even_if_send_fails(self):
        original = self.stage(0)
        _,models = self.receiver.commit(*original)
        control,acks,frames = self.stage(1)
        self.assertEqual(len(frames),1)
        for bad in ([],original[2][:1]):
            with self.assertRaises(ValueError):
                self.receiver.commit(control,acks,bad)
            with self.assertRaises(ValueError):
                self.receiver.read(1,models[1])
            with self.assertRaises(ValueError):
                self.owners[1].consume(models[1])
        self.assertNotIn(0,self.owners[0].records)
        self.assertNotIn((0,0),self.receiver.saved)
        _,live = self.receiver.commit(control,acks,frames)
        for bad in (models[0],live[1],alter(live[0])):
            with self.assertRaises(ValueError):
                self.receiver.read(0,bad)
            with self.assertRaises(ValueError):
                self.owners[0].consume(bad)
        self.assertEqual(self.owners[0].consume(live[0]),self.receiver.read(0,live[0]))
        for step,owner in ((2,3),(3,7)):
            control,acks,frames = self.stage(step)
            self.assertEqual(frames,[])
            incomplete = dict(acks)
            incomplete.pop(owner)
            with self.assertRaises(ValueError):
                self.receiver.commit(control,incomplete,frames)
            _,after = self.receiver.commit(control,acks,frames)
            self.assertNotIn(owner,after)
            self.assertTrue(self.owners[owner].dead)
            self.assertFalse(self.owners[owner].records)
            with self.assertRaises(ValueError):
                self.owners[owner].frame((owner,0))
            with self.assertRaises(ValueError):
                self.receiver.read(owner,after[0])

    def test_group_bounds_and_exact_little_endian(self):
        actual = sum(native.restore(v) for v in self.raw)
        for summed in (True,False):
            data = b.compress(self.raw,summed)
            np.testing.assert_array_equal(actual,b.read_payload(data,32,summed))
            for bad in (data[:-1],data+data,zlib.compress(b"\0"*500000)):
                with self.assertRaises(ValueError):
                    b.read_payload(bad,32,summed)
        flat = b.sum_bytes(actual)
        self.assertEqual(len(flat),4680)
        for invalid in (0,65):
            with self.assertRaises(ValueError):
                b.read_payload(zlib.compress(flat),invalid,True)
        with self.assertRaises(ValueError):
            b.read_group(flat[:-2]+b"\xff\xff",32,True)

    def test_rebuild_starts_with_only_permitted_records(self):
        owners,_ = run.make_owners("panel","owner_sum",self.raw,4)
        self.assertEqual(sorted(owners),[0,1,2,4,5,6])
        self.assertNotIn(0,owners[0].records)
        self.assertEqual(sum(len(x.records) for x in owners.values()),23)

    def test_frozen_costs_and_consumption(self):
        data = json.loads((HERE/"public_transport_batch_results.json").read_bytes())
        self.assertEqual(run.pins(),data["pins"])
        self.assertEqual(len(data["receiving_heads"]["results"]),30)
        self.assertEqual(data["real_users"],0)
        self.assertFalse(data["payment"] or data["network"] or data["consensus"])
        for panel in data["panels"].values():
            self.assertEqual(panel["consumer"]["seventh_out"],panel["consumer"]["rebuild"])
            for mode,entries in panel["methods"].items():
                self.assertEqual(run.totals(entries),panel["totals"][mode])
                for step,event in enumerate(b.STEPS):
                    rec = entries[event]
                    self.assertEqual(rec["head"],panel["consumer"][event]["head"])
                    cost = dict(rec["cost"])
                    self.assertEqual(cost.pop("total"),sum(cost.values()))
                    self.assertEqual(cost["model_weights"],rec["active"]*rx.HEAD.size)
                    self.assertEqual(cost["return_statistics"],rx.MATRIX.size)
                    self.assertEqual(cost["model_versions"],rec["active"]*b.MODEL.size)
                    self.assertEqual(cost["frame_overhead"],rec["received_groups"]*(b.FRAME.size+32))
                    self.assertEqual(cost["acknowledgements"],
                                     b.ACK.size*len(b.recipients(panel["files"],step)))
            for phase,saving in panel["primary_savings"].items():
                self.assertEqual(saving,panel["totals"]["file"][phase]-
                                 panel["totals"]["owner_sum"][phase])
                self.assertGreater(saving,0)


if __name__=="__main__":
    unittest.main()
