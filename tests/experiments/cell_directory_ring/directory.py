"""One logical directory slot. It knows its own shard records and one successor."""
from pathlib import Path
from time import monotonic_ns as now
import json
import selectors
import socket
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"cell_directory_discovery"))
from wire import IP,frame,receive,request,count,require


class Directory:
    def __init__(self,slot,tag):
        self.slot=slot
        self.tag=tag
        self.epoch=0
        self.records={}
        self.log=dict(served={},sent={},state=[],routes=[])

    def state(self):
        mask=sum(1<<(v-2) for v in self.records)
        self.log["state"].append([self.epoch,mask])

    def fetch(self,v,remaining):
        if v in self.records:
            return 0,self.records[v]
        if remaining==0:
            return 0,b""
        query=bytes([self.epoch,v,remaining-1])
        raw=request(self.next,self.tag,b"F",query,self.log["sent"])
        require(len(raw) in (1,44),"forwarded record")
        return raw[0],raw[1:]

    def view(self,g):
        t=now()
        replies={}
        hops=0
        def obtain(v):
            nonlocal hops
            steps,part=self.fetch(v,self.live.bit_count()-1)
            hops+=steps
            if not part:
                return False
            require(part[0]==v and len(part)==43,"shard version")
            replies[v]=part
            return True
        complete=obtain(g)
        if complete:
            deps=replies[g][1]
            for v in range(2,8):
                if v!=g and deps>>(v-2)&1 and not obtain(v):
                    complete=False
                    break
        self.log["routes"].append([self.epoch,g,hops,int(complete)])
        if not complete:
            return struct.pack(">QB",t,0)
        dims=replies[g][2:5]
        limit=min(int.from_bytes(r[5:13],"big") for r in replies.values())
        require(now()<limit and all(b[2:5]==dims for b in replies.values()),"common live profile")
        out=bytearray(struct.pack(">QB",t,3))
        for site in range(3):
            j=13+10*site
            port=replies[g][j:j+2]
            out.extend(port+struct.pack(">Q",limit)+b"DIR1"+dims+bytes([site]))
            for v in range(2,8):
                if v in replies:
                    require(replies[v][j:j+2]==port,"common site")
                    out.extend(replies[v][j+2:j+10])
                else:
                    out.extend(struct.pack(">BBHI",v,255,0,0))
        return bytes(out)

    def respond(self,body):
        op,tag,p=body[:1],body[1:5],body[5:]
        require(tag==self.tag,"known public collection")
        if op==b"C":
            epoch,live,nxt=struct.unpack(">BBH",p)
            require(epoch==self.epoch+1 and live>>self.slot&1,"membership transition")
            self.epoch,self.live,self.next=epoch,live,nxt
            self.state()
            return b"K"
        if op==b"V":
            return self.view(p[0])
        require(p[0]==self.epoch,"same membership epoch")
        if op==b"F":
            steps,data=self.fetch(p[1],p[2])
            return bytes([steps+1])+data
        if op==b"H":
            return request(self.next,self.tag,b"Q",p[:1]+self.records[p[1]],self.log["sent"])
        require(op in (b"P",b"Q") and len(p)==44,"place one shard")
        v=p[1]
        require(v not in self.records,"new slot allocation")
        if op==b"P":
            require((v-2)%4==self.slot,"initial primary")
        self.records[v]=p[1:]
        self.state()
        if op==b"P":
            return request(self.next,self.tag,b"Q",p,self.log["sent"])
        return bytes([v])


def main():
    d=Directory(int(sys.argv[1]),sys.argv[2].encode("ascii"))
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock,selectors.DefaultSelector() as sel:
        sock.bind((IP,0))
        sock.listen(4)
        sel.register(sock,selectors.EVENT_READ,0)
        sel.register(sys.stdin,selectors.EVENT_READ,1)
        print(sock.getsockname()[1],flush=True)
        while True:
            for event,_ in sel.select():
                if event.data:
                    require(sys.stdin.readline() in ("exit\n",""),"voluntary departure")
                    sock.close()
                    print(json.dumps(d.log,separators=(",",":")),flush=True)
                    return
                conn,_=sock.accept()
                with conn:
                    conn.settimeout(10)
                    body=receive(conn)
                    out=d.respond(body)
                    conn.sendall(frame(out))
                    count(d.log["served"],body[:1],body,out)


if __name__=="__main__":
    main()
