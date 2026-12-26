"""Serial coordinator over independently loaded public owner and control processes."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import public_transport_batch as b
import public_transport_batch_run as local
import public_transport_ledger as durable
import public_transport_peer as peer
import public_transport_receiver as rx
from public_transport_source import digest, require


def assignment(raw, bans, role):
    return {i:raw[i] for i in durable.live_set(len(raw), bans)
            if role == peer.CONTROL or i%8 == role}


def parallel_map(fn, inputs, *, cleanup=None):
    with ThreadPoolExecutor(max_workers=len(inputs)) as pool:
        pending = {i:pool.submit(fn,i) for i in inputs}
    try:
        return {i:f.result() for i,f in pending.items()}
    except BaseException:
        if cleanup is not None:
            for f in pending.values():
                if f.exception() is None:
                    cleanup(f.result())
        raise


def publication(auth, matrix, head, count):
    batch = sha256(auth.wire()).digest()
    response = rx.response(batch,len(auth.entries),matrix,head)
    weights = response[-rx.HEAD.size:]
    expected = {i:b.MODEL.pack(b"BAM1",batch,i,auth.step,sha256(weights).digest())+weights
                for i in range(8) if b.allowed_mask(count,i,auth.step)}
    return response,expected


class Session:
    def __init__(self, journal, task, mode, raw):
        self.journal = journal
        self.task = task
        self.mode = mode
        self.raw = raw
        self.count = len(raw)
        self.peers = {}
        self.state = None
        self.previous_total = 0
        self.last = None

    def __enter__(self):
        return self

    def __exit__(self,*_):
        for p in self.peers.values():
            if not p.closed:
                p.abort()

    def _open(self):
        require(not self.peers and self.state.stage in (0,4),"fresh session")
        self.name = self.task + "-" + self.state.ticket
        self.receiver = b.Receiver(self.name,self.mode,self.count)
        roles = sorted({i%8 for i in durable.live_set(self.count,self.state.bans)})+[peer.CONTROL]
        def spawn(role):
            return peer.Peer(self.name,self.mode,role,self.count,
                             assignment(self.raw,self.state.bans,role))
        self.peers = parallel_map(spawn,roles,cleanup=peer.Peer.abort)
        require(len({p.process.pid for p in self.peers.values()})==len(roles),"process identity")

    def prepare(self, step, matrix, head):
        self.state = self.journal.begin(step)
        fresh = not self.peers
        if fresh:
            self._open()
        self.starts = {}
        if fresh:
            self.starts = {i:b.startup(self.receiver.scope,i,self.mode,self.count)
                           for i in self.peers if i!=peer.CONTROL}
        previous = self.receiver.previous
        self.control = self.peers[peer.CONTROL].request(b"C"+bytes([step])+previous)
        self.auth = b.registration(self.name,self.mode,step,previous,self.raw)
        require(self.auth.wire()==self.control, "authority disagreement")
        self.keys = self.receiver.stage(self.auth)
        self.expected,self.targets = publication(self.auth,matrix,head,self.count)
        self.journal.plan(self.state.ticket,self.expected,self.targets)
        self.commands = self.auth.commands(self.count)
        return self.state.ticket

    def collect(self):
        def send(i):
            reply = self.peers[i].request(b"G"+self.starts.get(i,b"")+self.commands[i])
            keys = [key for key in self.keys if key[0]==i]
            return reply[:b.ACK.size],peer.read_frames(reply[b.ACK.size:],len(keys))
        data = parallel_map(send,sorted(self.commands))
        self.acks = {i:v[0] for i,v in data.items()}
        self.frames = [f for _,packets in data.values() for f in packets]
        return self.frames

    def commit(self):
        response,models = self.receiver.commit(self.control,self.acks,self.frames)
        returned = rx.readback(response,self.expected)
        require(models == self.targets, "endpoint bundle")
        acknowledgement = self.peers[peer.CONTROL].request(b"R"+response)
        require(acknowledgement==sha256(response).digest(), "authority acknowledgement")
        ticket = self.state.ticket
        approval = self.journal.release(ticket,response,models)
        require(approval.accepted==digest(response),"durable reply")
        for i,payload in models.items():
            with self.journal.delivery(ticket,i,payload):
                require(self.receiver.read(i,payload)==response[-rx.HEAD.size:], "closed delivery")
                confirmation = self.peers[i].request(b"M"+payload)
                require(confirmation==sha256(payload).digest(),"unconfirmed model")
        self.last = ticket,response,models
        return returned

    def account(self, final):
        _,response,models = self.last
        base = local.cost(self.starts,self.control,self.commands,self.acks,self.frames,response,models)
        fresh = len(self.peers) if self.starts else 0
        messages = 2+len(self.commands)+len(models)
        extra = dict(assignment=fresh*(peer.FRAME_LEN.size+peer.HEADER.size),
                     framing=messages*(2*peer.FRAME_LEN.size+1), control_chain=33,
                     delivery_checks=32*(1+len(models)))
        amount = sum(p.channel.tx+p.channel.rx for p in self.peers.values())
        tcp = amount-self.previous_total
        self.previous_total = amount
        require(tcp==base["total"]+sum(extra.values()),"traffic accounting")
        load = sum(p.records for p in self.peers.values()) if fresh else 0
        metadata = sum(p.loaded for p in self.peers.values())-load if fresh else 0
        reports = sum(p.finish() for p in self.peers.values()) if final else 0
        return dict(base=base, tcp_extra=extra, tcp=tcp, pipe_records=load,
                    pipe_metadata=metadata, pipe_verification=reports,
                    processes_started=fresh, application_total=tcp+load+metadata+reports)
