from hashlib import sha256
import itertools
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import public_transport_batch as b
import public_transport_ledger as ledger
import public_transport_peer as peer
import public_transport_session as session
import public_transport_tcp_recovery as faults
import public_transport_tcp_run as tcp
from public_transport_source import HERE, digest


def record(owner):
    return owner.to_bytes(1,"little")*b.native.SIZE


class VersionChain(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.scope = b.profile("fixture","owner_sum")
        self.models = {i:bytes([i]) for i in range(8)}

    def make(self,name):
        return ledger.Journal(self.root/name,self.scope,32,create=True)

    def test_all_notice_orders_are_monotone_across_restarts(self):
        for n,order in enumerate(itertools.permutations(ledger.NOTICES)):
            host = self.make(str(n))
            old = host.begin(0)
            host.plan(old.ticket,b"prior",self.models)
            host.release(old.ticket,b"prior",self.models)
            allowed = set(range(32))
            for item in order:
                state = host.withdraw(item)
                self.assertFalse(state.accepted or state.models)
                allowed -= {i for i in allowed if not ledger.approved(i,ledger.NOTICES[item])}
                host = ledger.Journal(host.root,self.scope,32)
                self.assertEqual(host.snapshot(),state)
                self.assertEqual(host.withdraw(item),state)
                self.assertEqual(set(ledger.live_set(32,state.bans)),allowed)
                with self.assertRaises(ValueError):
                    faults.consume(host,old.ticket,0,self.models[0])
                with self.assertRaises(ValueError):
                    host.begin(0)
            self.assertEqual(host.snapshot().bans,7)
            with self.assertRaises(ValueError):
                host.plan(host.begin(4).ticket,b"old",self.models)

    def test_unreleased_or_changed_reply_and_subscription_are_rejected(self):
        host = self.make("one")
        ticket = host.begin(0).ticket
        with self.assertRaises(ValueError):
            host.release(ticket,b"head",self.models)
        host.plan(ticket,b"head",self.models)
        for receipt,models in ((b"other",self.models),(b"head",{**self.models,0:b"different"})):
            with self.assertRaises(ValueError):
                host.release(ticket,receipt,models)
        host.release(ticket,b"head",self.models)
        with self.assertRaises(ValueError):
            host.release(ticket,b"head",self.models)
        with self.assertRaises(ValueError):
            faults.consume(host,ticket,0,self.models[1])
        old = host.begin(0)
        host.plan(old.ticket,b"again",self.models)
        host.withdraw("owner7")
        with self.assertRaises(ValueError):
            host.release(old.ticket,b"again",self.models)

    def test_disconnected_owner_cannot_reverse_old_frontier(self):
        host = self.make("outage")
        for notice in ledger.NOTICES:
            host.withdraw(notice)
        owners = {i:bytes([i]) for i in range(8) if i not in (3,7)}
        for i in range(24):
            ticket = host.begin(4).ticket
            wire = str(i).encode()
            host.plan(ticket,wire,owners)
            host.release(ticket,wire,owners)
            if i == 0:
                first = ticket
            else:
                with self.assertRaises(ValueError):
                    faults.consume(host,first,0,owners[0])
                with self.assertRaises(ValueError):
                    host.release(first,b"0",owners)
            with self.assertRaises(ValueError):
                host.begin(3)
            self.assertEqual(host.snapshot().bans,7)
            self.assertEqual(faults.consume(host,ticket,0,owners[0]),sha256(owners[0]).digest())

    def test_reopen_requires_history_and_retained_floor(self):
        for n,sql in enumerate(("DELETE FROM events", "UPDATE events SET n=n+1",
                                "UPDATE events SET payload=X'5B5D'")):
            host=self.make(str(n))
            host.withdraw("first")
            with sqlite3.connect(host.history) as db:
                db.execute(sql)
            db.close()
            with self.assertRaises(ValueError):
                ledger.Journal(host.root,self.scope,32)
        host=self.make("missing")
        host.withdraw("first")
        with self.assertRaises(ValueError):
            ledger.Journal(host.root,bytes(32),32)
        host.floor.unlink()
        with self.assertRaises(sqlite3.OperationalError):
            ledger.Journal(host.root,self.scope,32)
        self.assertFalse(host.floor.exists())


class Protocol(unittest.TestCase):
    def test_endpoint_assignment_is_disjoint(self):
        raw = [record(i) for i in range(32)]
        for bans in range(8):
            grant = {}
            for owner in range(8):
                selected = session.assignment(raw,bans,owner)
                self.assertFalse(set(grant).intersection(selected))
                grant.update(selected)
                if selected:
                    data = peer.bootstrap("fixture","file",owner,len(raw),selected,1,bytes(32))
                    self.assertEqual(peer.unpack(data)[-1],selected)
                    for invalid in (data[:-1],data+b"\x00"):
                        with self.assertRaises(ValueError):
                            peer.unpack(invalid)
            self.assertEqual(grant,session.assignment(raw,bans,peer.CONTROL))
        with self.assertRaises(ValueError):
            peer.bootstrap("fixture","file",1,32,{0:raw[0]},1,bytes(32))

    def test_delivery_boundaries_are_exact(self):
        with self.assertRaises(ValueError):
            peer.read_frames(b"x",1)
        with self.assertRaises(ValueError):
            peer.read_frames(b"x",0)
        for mode in tcp.MODES:
            for step in range(5):
                expected = b.expected(32,step,mode)
                original = {} if step in (0,4) else b.expected(32,step-1,mode)
                pairs = [key for i in b.recipients(32,step)
                         for key in peer.differences(mode,32,step,i)]
                self.assertEqual(pairs,sorted(k for k in expected if original.get(k)!=expected[k]))

    def test_report_reconciles_both_sides(self):
        measured = json.loads((HERE/"public_transport_tcp_results.json").read_bytes())
        failures = json.loads((HERE/"public_transport_tcp_recovery.json").read_bytes())
        self.assertEqual(failures["pins"],measured["pins"])
        self.assertEqual(failures["probe"],digest((HERE/"public_transport_tcp_recovery.py").read_bytes()))
        self.assertEqual(measured["pins"],tcp.pins())
        self.assertEqual(measured["hia_reproduced"],30)
        total_processes = 0
        base,_ = tcp.inputs()
        for task,data in measured["panels"].items():
            expected = base["panels"][task]
            recovery = failures["panels"][task]
            self.assertEqual(recovery["recovered_readout"],expected["consumer"]["rebuild"]["head"])
            self.assertEqual(recovery["old_deliveries_refused"],16)
            self.assertEqual(recovery["final_owners"],6)
            for mode,events in data["methods"].items():
                self.assertEqual(tcp.totals(events),data["summary"][mode])
                for step,event in enumerate(b.STEPS):
                    measured_cost = events[event]["cost"]
                    total_processes += measured_cost["processes_started"]
                    self.assertEqual(expected["methods"][mode][event]["cost"],measured_cost["base"])
                    self.assertEqual(measured_cost["tcp"],measured_cost["base"]["total"]+
                                     sum(measured_cost["tcp_extra"].values()))
                    self.assertEqual(measured_cost["application_total"],measured_cost["tcp"]+
                                     sum(v for k,v in measured_cost.items() if k.startswith("pipe_")))
                    self.assertEqual(events[event]["grants"],[8,8,7,6,6][step])
                    self.assertEqual(events[event]["height"],[3,7,11,15,18][step])
                    self.assertEqual(data["scores"][event],expected["consumer"][event]["score_digest"])
        self.assertEqual(total_processes,96)


if __name__=="__main__":
    unittest.main()
