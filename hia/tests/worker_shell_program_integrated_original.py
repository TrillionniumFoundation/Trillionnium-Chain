"""Strict integration-cfg projection before the frozen shell source inverse.

The finite native harness keeps its original independent Rust oracle. Ordinary
selected Worker test builds omit that unused private fallback function.
"""
from pathlib import Path
import json
from hia.tests import worker_shell_program_original as finite

INVERSE_PATH=finite.INVERSE_PATH
INVERSE_IDENTITY=finite.INVERSE_IDENTITY
MAIN_PATH=finite.MAIN_PATH
INTEGRATION_PATH="hia/platform/worker_shell_program_v1/integration_source_inverse.json"
INTEGRATION_IDENTITY={'bytes': 1803, 'sha256': '34faecd6b03583782fa0dcf5a4af0886996a371de445b5a8e47908bdd2ba7064'}
identity=finite.identity
regular=finite.regular
def integration_contract(root):
 root=Path(root)
 if Path(finite.__file__).resolve()!=root/"hia/tests/worker_shell_program_original.py":
  raise ValueError("Frozen shell helper belongs to another checkout")
 if identity(regular(root/"hia/tests/worker_shell_program_original.py"))!={"bytes":2272,"sha256":"40165ffa7ba1237ee35a041031e52704f973683a9f4f2f787cffa1be09d93afd"}:
  raise ValueError("Complete frozen shell helper differs")
 raw=regular(root/INTEGRATION_PATH)
 if identity(raw)!=INTEGRATION_IDENTITY:
  raise ValueError("Shell integration source inverse differs")
 value=json.loads(raw)
 if value["schema"]!="trnm.worker-shell-program.integration-source-inverse.v1":
  raise ValueError("Shell integration source inverse schema differs")
 if value["frozen_inverse"]!={"path":INVERSE_PATH,"identity":INVERSE_IDENTITY}:
  raise ValueError("Frozen standalone inverse reference differs")
 return value
def contract(root):
 integration_contract(root)
 return finite.contract(root)
def recover_source(root,relative,raw):
 description=integration_contract(root)
 if relative==MAIN_PATH:
  item=description["main"]
  if identity(raw)!=item["current"]:
   raise ValueError("Current integrated shell main differs")
  region=item["region"];current=region["current"].encode()
  if raw.count(current)!=1:
   raise ValueError("Shell fallback configuration region differs")
  recovered=raw.replace(current,region["standalone"].encode(),1)
  if identity(recovered)!=item["standalone"]:
   raise ValueError("Complete standalone shell main was not recovered")
  raw=recovered
 return finite.recover_source(root,relative,raw)
def read_original_main(root):
 root=Path(root)
 return recover_source(root,MAIN_PATH,regular(root/MAIN_PATH))
