"""Ephemeral directory or site. All ordinary shutdowns use the owner's control pipe."""
from pathlib import Path
from time import monotonic_ns as now
import json
import os
import selectors
import socket
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from wire import IP,count,frame,receive,request,require

TTL=4_000_000_000


def report(obj):
    print(json.dumps(obj,separators=(",",":")),flush=True)


def main():
    tag=sys.argv[1].encode("ascii")
    site=len(sys.argv)>2
    subscriptions={}
    calls={}
    events=[]
    if site:
        root=Path(sys.argv[2])
        entry=int(sys.argv[3])
        wire=(root/"inventory").read_bytes()
        require(len(wire)==56 and wire[:4]==b"DIR1","catalog")
    def operation(body):
        kind=body[:1]
        require(body[1:5]==tag,"test collection")
        rest=body[5:]
        if site:
            if kind==b"I":
                return wire
            g=rest[0]
            require(2<=g<=7,"generation")
            if kind==b"M":
                return (root/f"{g}.map").read_bytes()
            require(kind==b"D","range operation")
            pos,n=struct.unpack(">II",rest[1:])
            with (root/f"{g}.lane").open("rb") as f:
                payload=os.pread(f.fileno(),n,pos)
            require(len(payload)==n,"read length")
            return payload
        instant=now()
        if kind==b"R":
            port=int.from_bytes(rest[:2],"big")
            inventory=rest[2:]
            sid=inventory[7]
            limit=instant+TTL
            subscriptions[sid]=(port,limit,inventory)
            events.append(["R",instant,sid,limit])
            return struct.pack(">Q",limit)
        if kind==b"W":
            site_id,old_port=struct.unpack(">BH",rest)
            published,until,_=subscriptions[site_id]
            require(old_port==published and instant<until,"retiring live offer")
            del subscriptions[site_id]
            events.append(["W",instant,site_id,until])
            return struct.pack(">Q",instant)
        require(kind in (b"L",b"V"),"directory action")
        generation=rest[0]
        rows=[]
        mask=0
        for i,(port,until,inv) in sorted(subscriptions.items()):
            if instant<until:
                rows.append(struct.pack(">HQ",port,until)+(inv if kind==b"V" else bytes([i])))
                mask|=1<<i
        events.append([kind.decode(),instant,generation,mask])
        return struct.pack(">QB",instant,len(rows))+b"".join(rows)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener,selectors.DefaultSelector() as events_in:
        listener.bind((IP,0))
        listener.listen(4)
        number=listener.getsockname()[1]
        events_in.register(listener,selectors.EVENT_READ,"socket")
        events_in.register(sys.stdin,selectors.EVENT_READ,"pipe")
        report({"port":number})
        while True:
            for key,_ in events_in.select():
                if key.data=="pipe":
                    command=sys.stdin.readline()
                    if command=="renew\n" and site:
                        ans=request(entry,tag,b"R",struct.pack(">H",number)+wire,calls)
                        report({"until":int.from_bytes(ans,"big")})
                    elif command=="leave\n" and site:
                        msg=struct.pack(">BH",wire[7],number)
                        reply=request(entry,tag,b"W",msg,calls)
                        report({"withdrawn":int.from_bytes(reply,"big")})
                    else:
                        require(command in ("","exit\n"),"control")
                        listener.close()
                        report({"calls":calls,"events":events,"exit":now()})
                        return
                else:
                    sock,_=listener.accept()
                    with sock:
                        sock.settimeout(10)
                        request_body=receive(sock)
                        reply=operation(request_body)
                        sock.sendall(frame(reply))
                        count(calls,request_body[:1],request_body,reply)


if __name__=="__main__":
    main()
