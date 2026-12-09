"""Fixture-only encoding of original typed root fields; no runtime business path."""
import hashlib
PROFILE=b"TRNM/Release/PQ/ML-DSA-65/v1\0"
def number(value,size=8,endian="little"):return value.to_bytes(size,endian)
def role_wire(role,endian="little"):
 threshold,keys=role
 return number(threshold,2,endian)+number(len(keys),8,endian)+b"".join(
  key+number(len(spki),8,endian)+spki for key,spki in sorted(keys))
def wire(root):
 return (b"RLPROOT1"+root["network"]+number(root["generation"])+number(root["expiry"])+root["previous"]+
  role_wire(root["offline"])+number(len(root["roles"]))+
  b"".join(bytes([tag])+role_wire(role) for tag,role in sorted(root["roles"].items())))
def fixture_message(root):
 encoded=(PROFILE+b"\0"+root["network"]+number(root["generation"],endian="big")+
  number(root["expiry"],endian="big")+root["previous"]+role_wire(root["offline"],"big")+
  b"".join(bytes([tag])+role_wire(role,"big") for tag,role in sorted(root["roles"].items())))
 return PROFILE+b"\0"+hashlib.sha512(encoded).digest()
def fixture_pin(root):return hashlib.sha256(fixture_message(root)).digest()
