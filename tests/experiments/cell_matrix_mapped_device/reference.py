"""CPU-only byte oracle. The device program is read as bytes and never imported."""
import argparse
import json
import lzma
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import zlib

HERE=Path(__file__).resolve().parent
PEER=HERE.parent/"cell_matrix_weight_profiles"
sys.path.insert(0,str(PEER))
from samples import Profile,compact,need,sha

SOURCE="5a5af8ee805ccd587956950f033a5cf0a9ce102424e004f1c404578ae78091e8"
GENERATOR="fd4a994d4159cbe79c4a282896fa4a272d83d222b80b596ce95da3df511a5d6a"
CASES=("normal32","normal16")
CONFIGS=((16384,"bundle"),(16384,"page"),(1024,"page"),(1024,"bundle"))
MOVES=((2,3),(3,4),(4,5),(5,6),(6,7),(2,7))


def inputs():
    raw=(HERE/"mapped.py").read_bytes()
    generator=(PEER/"samples.py").read_bytes()
    need(sha(raw)==SOURCE,"mapped.py source changed")
    need(sha(generator)==GENERATOR and raw.startswith(generator),"public generator changed")


def wire(entries,g,width,u,mode):
    # Pages have a common run if their stream and decoded-minus-logical offset agree.
    controls=struct.pack(">4sBBBBI",b"MGS2",g,width,u//1024,int(mode=="page"),len(entries))
    logical=0
    runs=[]
    for data,(tag,pos,n,decoded) in entries:
        key=(tag,pos,n,decoded-logical)
        if runs and runs[-1][0]==key:
            runs[-1][1]+=1
        else:
            runs.append([key,1,decoded])
        logical+=len(data)
    for (tag,pos,n,_),run,offset in runs:
        controls+=struct.pack(">HB7I",run,tag,pos,n,pos,n,pos,n,offset)
    return [len(controls),len(zlib.compress(controls,9))]


def archive(p,u,mode,previous):
    known={}
    raw_views={}
    sizes={}
    map_bytes={}
    for g,members in p.gens.items():
        pages=tuple(f[q:q+u] for f in members for q in range(0,len(f),u))
        first=list(dict.fromkeys(x for x in pages if x not in known))
        base=0
        for group in ([first] if mode=="bundle" else [[x] for x in first]):
            body=b"".join(group)
            encoded=lzma.compress(body,preset=1)
            need(len(encoded)%2==0,"even stripe")
            extent=g,base,len(encoded)//2
            sizes[extent]=len(body)
            base+=len(encoded)//2
            at=0
            for x in group:
                known[x]=(*extent,at)
                at+=len(x)
        lengths=wire([(x,known[x]) for x in pages],g,p.width,u,mode)
        old=previous["pub"][g-2]
        need([sum(map(len,first)),len(pages),len(first),base,lengths]==
             [old[k] for k in ("raw","refs","pages","lane","view")],"publisher evidence")
        need(sha(b"".join(members))==previous["versions"][g-2],"complete release")
        raw_views[g]=pages
        map_bytes[g]=lengths[1]
    return raw_views,known,sizes,map_bytes


def expected(p,u,mode):
    prev=json.loads((PEER/"records"/f"{p.kind}-{u}-{mode}.json").read_bytes())
    views,storage,decoded,control=archive(p,u,mode,prev)
    count=3*((88+p.width*131072+u-1)//u)
    matrix=[]
    for a,b in MOVES:
        before,after=views[a],views[b]
        need(len(after)==len(before)==count+2,"tensor and metadata shape")
        changes=[i for i,(x,y) in enumerate(zip(before,after)) if x!=y]
        need(changes[-1]==count+1 and count not in changes,"only runtime changes in metadata")
        charges=[]
        for which in range(3):
            indices=range(count+2) if which==0 else changes
            groups={storage[after[i]][:3] for i in indices}
            wire_input=sum(2*n for _,_,n in groups)
            unpack=sum(decoded[x] for x in groups)
            tensors=sum(i<count for i in indices)
            host=count*u if which<2 else tensors*(u+8)
            charges.append([control[b],wire_input,2*len(groups),unpack,tensors,host])
        need(charges[0][:4]==prev["cold"][b-2][:4],"historical cold request")
        matrix.append([a,b,u,mode,charges])
    return matrix


def replay(p,unit,style,matrix,root):
    """Exercise the previously published file writer and reader as a second check."""
    from measure import publish,Reader
    with TemporaryDirectory(dir=root) as temp:
        path=Path(temp)
        index={}
        for g,files in p.gens.items():
            publish(path,p,g,files,unit,style,index)
        for a,b,u,mode,charges in matrix:
            base=Reader(path,p,u,mode).directory(a)
            parent=[f[j:j+u] for f in p.gens[a] for j in range(0,len(f),u)]
            n=len(parent)-2
            padded=[part.ljust(u,b"\0") for part in parent[:n]]
            for i,quote in enumerate(charges):
                reader=Reader(path,p,u,mode)
                table=reader.directory(b)
                selected=[q for q in range(n) if not i or table[q]!=base[q]]
                metadata=[parent[q] if i and base[q]==table[q] else reader.fetch(table[q],0,reader.sizes[q])
                          for q in range(n,n+2)]
                material=padded.copy()
                for q in selected:
                    material[q]=reader.fetch(table[q],0,reader.sizes[q]).ljust(u,b"\0")
                if i==2:
                    charged=sum(len(material[q])+len(q.to_bytes(8,"little")) for q in selected)
                else:
                    charged=sum(map(len,material))
                need([*reader.counts,len(selected),charged]==quote,"file reader counters")
                stride=n//3
                files=[b"".join(material[z:z+stride])[:88+p.width*131072] for z in range(0,n,stride)]
                need(tuple(files+metadata)==p.gens[b],"target reconstruction")


def generate(with_files=False,root=None):
    inputs()
    rows={}
    for kind in CASES:
        p=Profile(kind)
        rows[kind]=[]
        for u,mode in CONFIGS:
            matrix=expected(p,u,mode)
            if with_files:
                replay(p,u,mode,matrix,root)
            rows[kind].extend(matrix)
    return {"source":SOURCE,"generator":GENERATOR,"results":rows}


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--files",action="store_true")
    cli.add_argument("--temp",type=Path)
    a=cli.parse_args()
    print(compact(generate(a.files,a.temp)).decode())
