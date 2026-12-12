#!/usr/bin/env python3
"""Verify retained ordinary resolver evidence without running target programs."""
import argparse,hashlib,json,tarfile
from pathlib import Path
def sha(data):return hashlib.sha256(data).hexdigest()
def require(condition,message):
 if not condition:raise ValueError(message)
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("archive",type=Path);parser.add_argument("manifest",type=Path);args=parser.parse_args()
manifest_bytes=args.manifest.read_bytes()
require(sha(manifest_bytes)=="4fb43b15347d2879e69509062549a13b04f37c616a0f6735f28a9727e7c90603","original export manifest differs")
manifest=json.loads(manifest_bytes);raw=args.archive.read_bytes()
require(len(raw)==431940 and sha(raw)=="858debec55984d52cfa829298a630acef2a83180557f038db0e231648c9a9fa2","archive differs")
expected={row["path"]:row for row in manifest["original_files"]}
require(len(expected)==len(manifest["original_files"])==247 and sum(row["bytes"] for row in manifest["original_files"])==11208829,"original file count differs")
files={}
with tarfile.open(args.archive,"r:xz") as archive:
 for member in archive:
  require(member.isfile() and member.name in expected and member.name not in files,"unexpected member");row=expected[member.name]
  require(member.size==row["bytes"] and member.size<=4518146,"unexpected member size");data=archive.extractfile(member).read()
  require(len(data)==row["bytes"] and sha(data)==row["sha256"],"original bytes differ: "+member.name);files[member.name]=data
require(set(files)==set(expected),"missing original files")
states={}
for label in ("preparation02-failed","offline03-failed","resolver04-commit-failed","commit-and-metadata05"):states[label]=json.loads(files[label+"/RESULT.json"])
for label in ("preparation02-failed","offline03-failed","resolver04-commit-failed"):require(states[label]["status"]=="FAILED","known original failure differs")
result=states["commit-and-metadata05"]
require(result["status"]=="PASS_ACTUAL_NORMAL_RESOLVER_AND_BOTH_LOCKED_GRAPHS","successful result differs")
require(result["commit"]=="33e8a7256f54328c8bb764d3fa09f75bf52fa3a9" and result["tree"]=="7fda444731acb216d71e1e765083dc3a3655cb67","actual source identity differs")
require(result["normal_packages"]==188 and result["fuzz_packages"]==155 and result["shared_dependency_version_mismatches"]==[],"lock graph correspondence differs")
require(result["native_lock_unchanged"] is True and result["fuzz_executed"] is False and result["native_tests_executed"]==0,"execution scope differs")
for name,expected_sha in (("native-metadata-locked","8e5a0522559cf620bb8eb13384a08a02959e7cfd9bb9e3d8e2f0e5f7bf6d2d11"),("committed-fuzz-metadata-locked","4d267d93156574ed30c92f88de7b4780f56a58efbbf2320deb7debc03c0fd581")):
 prefix="commit-and-metadata05/"+name;data=files[prefix+".stdout"];receipt=json.loads(files[prefix+".receipt.json"])
 require(sha(data)==expected_sha==receipt["stdout_sha256"] and receipt["exit_code"]==0,"original metadata receipt differs")
 require("--locked" in receipt["argv"] and "--offline" in receipt["argv"],"original metadata argv differs")
 require(receipt["source_commit"]==result["commit"] and receipt["source_tree"]==result["tree"],"metadata source binding differs");json.loads(data)
print(json.dumps({"schema":"trnm-original-resolver-evidence-readback-v1","status":"PASS_RETAINED_ORIGINAL_BYTES_AND_FIXED_NORMAL_METADATA","retained_original_files":247,"prior_failed_phases":3,"source_commit":result["commit"],"source_tree":result["tree"],"lock_packages":{"native":188,"independent_test_workspace":155},"shared_version_mismatches":0,"target_programs_executed":False,"native_tests_executed":0,"fuzz_executed":False,"remote_execution_independently_attested":False,"qualification":False,"production_activation":False},indent=2))
