"""Rational verification, using only the standard library and the prior bound checker."""
import json
from pathlib import Path

from exit_check import BASE,need,number,verify as verify_floor

HERE=Path(__file__).resolve().parent


def check(w,p,floor):
    need(set(p)=={"floor","loss","obstruction","allocation"})
    d=number(p["floor"])
    r=number(p["loss"])
    need(floor==str(d))
    proof=p["obstruction"]
    if r==0:
        need(proof is None)
    else:
        need(type(proof) is list and len(proof)==2 and type(proof[1]) is list)
        s,larger=proof
        need(type(s) is int and 0<s<16 and len(larger)==s.bit_count())
        length=cap=0
        for bit,t in zip((b for b in BASE if s&b),larger,strict=True):
            need(type(t) is int and 0<t<16 and (t&s)==s)
            length+=t.bit_count()-s.bit_count()
            cap+=w[t]-w[t-bit]
        need(length>0 and w[s]-cap==length*r)
    pay=p["allocation"]
    need(set(pay)=={str(i) for i in range(1,16)})
    edges=covers=0
    for key,shares in pay.items():
        s=int(key)
        need(type(shares) is list and len(shares)==4)
        for idx,bit in enumerate(BASE):
            if bit&s:
                value=number(shares[idx])
                if s.bit_count()>=3:
                    need(value>=d)
                for newcomer in BASE:
                    if not newcomer&s:
                        need(number(pay[str(s+newcomer)][idx])+r>=value)
                        edges+=1
            else:
                need(shares[idx] is None)
        need(sum(number(v) for v in shares if v is not None)==w[s])
        for t in range(1,16):
            if t&s==t:
                need(sum(number(shares[j]) for j,b in enumerate(BASE) if b&t)>=w[t])
                covers+=1
    need((edges,covers)==(48,65))
    return edges,covers


def verify(report):
    bounds=json.loads((HERE/"exit_floor.json").read_bytes())
    need(verify_floor(bounds)==35 and set(report)=={"input_sha256","panels"})
    need(report["input_sha256"]==bounds["input_sha256"])
    need(report["panels"].keys()==bounds["panels"].keys())
    old=json.loads((HERE/"local_price.json").read_bytes())["prices"]
    last=json.loads((HERE/"arrival_fourth.json").read_bytes())["fixed"]
    total=[0,0,0]
    for k,p in report["panels"].items():
        if k=="dev":
            row=old["development"]
        else:
            part,view=k.split("_")
            row=(last if part=="fourth" else old["tests"][part])[view]
        edges,covers=check(row["worth"],p,bounds["panels"][k]["conditional_floor"])
        total[0]+=15
        total[1]+=edges
        total[2]+=covers
    return tuple(total)


if __name__=="__main__":
    print(verify(json.loads((HERE/"population.json").read_bytes())))
