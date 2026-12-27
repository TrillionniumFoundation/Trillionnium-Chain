"""Exactly one length-prefixed request and reply per private loopback connection."""
import socket

IP="127.0.0.1"


def require(valid,subject):
    if not valid:
        raise ValueError(subject)


def frame(body):
    return len(body).to_bytes(4,"big")+body


def receive(sock):
    def read(n):
        data=bytearray()
        while len(data)<n:
            part=sock.recv(n-len(data))
            require(part,"complete application frame")
            data.extend(part)
        return bytes(data)
    n=int.from_bytes(read(4),"big")
    require(0<n<=2_000_000,"fixture frame")
    return read(n)


def count(log,kind,sent,reply):
    key=kind.decode()
    row=log.setdefault(key,[0,0,0])
    row[0]+=1
    row[1]+=len(sent)+4
    row[2]+=len(reply)+4


def request(port,tag,kind,payload,ledger):
    body=kind+tag+payload
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        sock.settimeout(10)
        sock.connect((IP,port))
        sock.sendall(frame(body))
        ans=receive(sock)
    count(ledger,kind,body,ans)
    return ans
