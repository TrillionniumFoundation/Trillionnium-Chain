import hashlib,json,pathlib,urllib.request
out=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop/trillionnium/target/bt-interop-observations")
url="https://api.github.com/repos/astral-sh/python-build-standalone/releases/tags/20261201"
request=urllib.request.Request(url,headers={"User-Agent":"trnm-bt-interop-audit","Accept":"application/vnd.github+json"})
with urllib.request.urlopen(request,timeout=20) as stream: raw=stream.read(4*1024*1024+1)
assert len(raw)<=4*1024*1024
(out/"python-standalone-20261201-release.json").write_bytes(raw)
release=json.loads(raw)
candidates=[a for a in release["assets"] if a["name"].startswith("cpython-3.13.") and "x86_64-unknown-linux-gnu-install_only_stripped.tar.gz" in a["name"] and "freethreaded" not in a["name"] and not a["name"].endswith(".sha256")]
assert len(candidates)==1,len(candidates)
a=candidates[0]
result={"tag":release["tag_name"],"target_commitish":release["target_commitish"],"published_at":release["published_at"],"release_id":release["id"],"metadata_sha256":hashlib.sha256(raw).hexdigest(),"asset":{k:a.get(k) for k in ["id","name","size","digest","browser_download_url","created_at","updated_at"]},"companion_checksum_assets":[{k:b[k] for k in ("name","browser_download_url","size")} for b in release["assets"] if b["name"]==a["name"]+".sha256"]}
(out/"python-standalone-modern-choice.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps(result),flush=True)
