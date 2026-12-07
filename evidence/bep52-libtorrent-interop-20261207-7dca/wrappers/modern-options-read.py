import hashlib,json,pathlib,shutil,sys,urllib.request
out=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop/trillionnium/target/bt-interop-observations")
result={"python_candidates":{name:shutil.which(name) for name in ("python3.12","python3.13","python3.14","uv","conda")},"pypi":{}}
for version in ("2.0.13","2.1.3"):
 url=f"https://pypi.org/pypi/libtorrent/{version}/json"
 try:
  with urllib.request.urlopen(url,timeout=15) as stream: raw=stream.read(2*1024*1024+1)
  assert len(raw)<=2*1024*1024
  (out/f"pypi-libtorrent-{version}.json").write_bytes(raw)
  data=json.loads(raw)
  wheels=[{"filename":r["filename"],"size":r["size"],"sha256":r["digests"]["sha256"],"url":r["url"],"upload_time_iso_8601":r["upload_time_iso_8601"]} for r in data["urls"] if "manylinux" in r["filename"] and "x86_64" in r["filename"] and any(tag in r["filename"] for tag in ("cp312","cp313","cp314"))]
  result["pypi"][version]={"metadata_url":url,"metadata_sha256":hashlib.sha256(raw).hexdigest(),"wheel_candidates":wheels}
 except Exception as e:result["pypi"][version]={"url":url,"error":str(e),"type":type(e).__name__}
(out/"modern-libtorrent-tool-options.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps(result),flush=True)
