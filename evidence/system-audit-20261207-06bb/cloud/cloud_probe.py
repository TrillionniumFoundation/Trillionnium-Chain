#!/usr/bin/env python3
"""Fixed-source, stdlib-only PoN boundary experiment. Output: result.json.

This does not execute the Rust Node or establish public throughput, useful model
improvement, quantum security, work hardness, or operator independence.
"""
import ast
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import struct
import sys
import time
import traceback
import types

SOURCE_COMMIT = "59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88"
WORK_SHA256 = '2b90584fc4f102e9eb40ed5ab138746f4a4b3748544cd287f076a8804c955c18'
WIRE_SHA256 = 'cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6'
WORK_BASE64 = 'IiIiSW5kZXBlbmRlbnQgc2NhbGFyIFB5dGhvbiBpbXBsZW1lbnRhdGlvbiBvZiB0aGUgZml4ZWQgcmVzZWFyY2ggd29yayByZWxhdGlvbi4KVGhpcyB2ZXJpZmllcyBjb3JyZWN0IHRyYW5zY3JpcHRzLCBub3QgY29uamVjdHVyZWQgY29zdCBoYXJkbmVzcyBvciBwdWJsaWMtbmV0d29yayBzZWN1cml0eS4KIiIiCmZyb20gX19mdXR1cmVfXyBpbXBvcnQgYW5ub3RhdGlvbnMKaW1wb3J0IGhhc2hsaWIsc3RydWN0CmZyb20gY29udHJhY3Rfd2lyZSBpbXBvcnQgSApOLFIsUT02NCw4LDQyOTQ5NjcyOTEKQ0VMTFM9TipOClBST09GX0JZVEVTPTQrMTIqQ0VMTFMrMzIKCmRlZiBmaWVsZF9ieXRlcyhhKTpyZXR1cm4gc3RydWN0LnBhY2soJzwnKydJJypsZW4oYSksKmEpCmRlZiBjaGVjayhhKToKICAgIGlmIGxlbihhKSE9Q0VMTFMgb3IgYW55KHR5cGUodilpcyBub3QgaW50IG9yIG5vdCAwPD12PFEgZm9yIHYgaW4gYSk6cmFpc2UgVmFsdWVFcnJvcignRklFTEQnKQpkZWYgdGFza19pZChhLGIpOmNoZWNrKGEpO2NoZWNrKGIpO3JldHVybiBIKCd0YXNrJyxmaWVsZF9ieXRlcyhhKSxmaWVsZF9ieXRlcyhiKSkKZGVmIGV4cGFuZChjLGxhYmVsLG4pOgogICAgb3V0PVtdO2NvdW50ZXI9MAogICAgd2hpbGUgbGVuKG91dCk8bjoKICAgICAgICBpZiBjb3VudGVyPj0xMjg6cmFpc2UgVmFsdWVFcnJvcigiTk9JU0VfQlVER0VUIikKICAgICAgICBjaHVuaz1IKCdub2lzZScsYyxieXRlcyhbbGFiZWxdKSxzdHJ1Y3QucGFjaygnPEknLGNvdW50ZXIpKTtjb3VudGVyKz0xCiAgICAgICAgb3V0LmV4dGVuZCh2IGZvcih2LClpbiBzdHJ1Y3QuaXRlcl91bnBhY2soJzxJJyxjaHVuaylpZiB2PFEpCiAgICByZXR1cm4gb3V0WzpuXQpkZWYgbW0oYSxiLG4sayxtKToKICAgIHJldHVybiBbc3VtKGFbaSprK3RdKmJbdCptK2pdZm9yIHQgaW4gcmFuZ2UoaykpJVEgZm9yIGkgaW4gcmFuZ2Uobilmb3IgaiBpbiByYW5nZShtKV0KZGVmIGV2YWx1YXRlKGMsYSxiKToKICAgIGNoZWNrKGEpO2NoZWNrKGIpCiAgICBlbCxlcixmbCxmcj1bZXhwYW5kKGMseCxOKlIpZm9yIHggaW4gcmFuZ2UoNCldCiAgICBlLGY9bW0oZWwsZXIsTixSLE4pLG1tKGZsLGZyLE4sUixOKQogICAgYWE9Wyh4K3kpJVEgZm9yIHgseSBpbiB6aXAoYSxlKV07YmI9Wyh4K3kpJVEgZm9yIHgseSBpbiB6aXAoYixmKV0KICAgIGNwPVswXSpDRUxMUzt0cmFjZT1oYXNobGliLnNoYTI1NihiJ1RSTk0tUE9OLVRSQUNFMVwwJytjKQogICAgZm9yIGkwIGluIHJhbmdlKDAsTixSKToKICAgICAgICBmb3IgajAgaW4gcmFuZ2UoMCxOLFIpOgogICAgICAgICAgICBmb3IgazAgaW4gcmFuZ2UoMCxOLFIpOgogICAgICAgICAgICAgICAgdGlsZT1bXQogICAgICAgICAgICAgICAgZm9yIGkgaW4gcmFuZ2UoaTAsaTArUik6CiAgICAgICAgICAgICAgICAgICAgZm9yIGogaW4gcmFuZ2UoajAsajArUik6CiAgICAgICAgICAgICAgICAgICAgICAgIHBvcz1pKk4rajtjcFtwb3NdPShjcFtwb3NdK3N1bShhYVtpKk4ra10qYmJbaypOK2pdZm9yIGsgaW4gcmFuZ2UoazAsazArUikpKSVRO3RpbGUuYXBwZW5kKGNwW3Bvc10pCiAgICAgICAgICAgICAgICB0cmFjZS51cGRhdGUoZmllbGRfYnl0ZXModGlsZSkpCiAgICBjMT1tbShtbShhLGZsLE4sTixSKSxmcixOLFIsTik7YzI9bW0oZWwsbW0oZXIsYmIsUixOLE4pLE4sUixOKQogICAgcHJvZHVjdD1bKHgteS16KSVRIGZvciB4LHkseiBpbiB6aXAoY3AsYzEsYzIpXQogICAgcmV0dXJuIHByb2R1Y3QsdHJhY2UuZGlnZXN0KCkKZGVmIHByb3ZlKGMsYSxiKToKICAgIHByb2R1Y3QsdHJhY2U9ZXZhbHVhdGUoYyxhLGIpCiAgICByZXR1cm4gYidQTlcxJytmaWVsZF9ieXRlcyhhKStmaWVsZF9ieXRlcyhiKStmaWVsZF9ieXRlcyhwcm9kdWN0KSt0cmFjZQpkZWYgcHJlY2hlY2soYyx0YXNrLHRhcmdldCxwcm9vZik6CiAgICAiIiJDaGVhcCBzeW50YWN0aWMvY29tbWl0bWVudCBmaWx0ZXIgb25seS4gUGFzc2luZyB0aGlzIGlzIE5PVCB2ZXJpZmllZCB3b3JrLgoKICAgIEluIHBhcnRpY3VsYXIgYSBmYWJyaWNhdGVkIHRyYWNlIHBhc3NpbmcgdGhlIGhhc2ggdGhyZXNob2xkIGNhbiBwYXNzIHRoaXMgZmlsdGVyOwogICAgY2FsbGVycyBzdGlsbCBuZWVkIHRoZSBjb21wbGV0ZSB0cmFuc2NyaXB0IGFuZCBwcm9kdWN0IGNoZWNrIGJlZm9yZSBhY2NlcHRhbmNlLgogICAgIiIiCiAgICBpZiBsZW4oYykhPTMyIG9yIGxlbih0YXNrKSE9MzIgb3IgbGVuKHRhcmdldCkhPTMyOnJhaXNlIFZhbHVlRXJyb3IoJ0xFTkdUSCcpCiAgICBpZiBsZW4ocHJvb2YpIT1QUk9PRl9CWVRFUzpyYWlzZSBWYWx1ZUVycm9yKCdMRU5HVEgnKQogICAgaWYgcHJvb2ZbOjRdIT1iJ1BOVzEnOnJhaXNlIFZhbHVlRXJyb3IoJ1ZFUlNJT04nKQogICAgdmFsdWVzPWxpc3Qoc3RydWN0LnVucGFjaygnPCcrJ0knKigzKkNFTExTKSxwcm9vZls0Oi0zMl0pKTthLGIscD12YWx1ZXNbOkNFTExTXSx2YWx1ZXNbQ0VMTFM6MipDRUxMU10sdmFsdWVzWzIqQ0VMTFM6XQogICAgY2hlY2socCkKICAgIGlmIHRhc2tfaWQoYSxiKSE9dGFzazpyYWlzZSBWYWx1ZUVycm9yKCdUQVNLJykKICAgIHRpY2tldD1IKCd0aWNrZXQnLGMscHJvb2ZbLTMyOl0pCiAgICBpZiB0YXJnZXQ9PWJ5dGVzKDMyKW9yIHRpY2tldD50YXJnZXQ6cmFpc2UgVmFsdWVFcnJvcignVEFSR0VUJykKICAgIHJldHVybiBhLGIscCx0aWNrZXQKCmRlZiB2ZXJpZnkoYyx0YXNrLHRhcmdldCxwcm9vZik6CiAgICBhLGIscCx0aWNrZXQ9cHJlY2hlY2soYyx0YXNrLHRhcmdldCxwcm9vZikKICAgIHByb2R1Y3QsdHJhY2U9ZXZhbHVhdGUoYyxhLGIpCiAgICBpZiB0cmFjZSE9cHJvb2ZbLTMyOl06cmFpc2UgVmFsdWVFcnJvcignVFJBTlNDUklQVCcpCiAgICBpZiBwIT1wcm9kdWN0OnJhaXNlIFZhbHVlRXJyb3IoJ1BST0RVQ1QnKQogICAgcmV0dXJuIHRpY2tldCxwcm9kdWN0Cg=='
WIRE_BASE64 = 'IiIiU2VwYXJhdGVseSBjb2RlZCBQeXRob24gd2lyZSBvcmFjbGUuIE5vIG5hdGl2ZS1jb2RlIGNhbGwgaXMgdXNlZCB0byBkZXJpdmUgYnl0ZXMuClB1YmxpYyBzY2hlbWFzIGluIGNvbmZpZy9wb24gYXJlIGxvYWRlZCBzdHJpY3RseTsgdW5zaWduZWQvZGVjb2RlZCByZWNvcmRzIGFyZSBub3QgYXV0aG9yaXR5LgoiIiIKZnJvbSBfX2Z1dHVyZV9fIGltcG9ydCBhbm5vdGF0aW9ucwpmcm9tIHBhdGhsaWIgaW1wb3J0IFBhdGgKaW1wb3J0IGhhc2hsaWIsanNvbixzdHJ1Y3Qsb3MKUk9PVD1QYXRoKF9fZmlsZV9fKS5yZXNvbHZlKCkucGFyZW50c1syXQoKZGVmIHVuaXF1ZShwYWlycyk6CiAgICBkPXt9CiAgICBmb3Igayx2IGluIHBhaXJzOgogICAgICAgIGlmIGsgaW4gZDpyYWlzZSBWYWx1ZUVycm9yKCdkdXBsaWNhdGUgSlNPTiBrZXknKQogICAgICAgIGRba109dgogICAgcmV0dXJuIGQKCmRlZiByZWFkX2NvbmZpZyhwYXRoKToKICAgIHJldHVybiBqc29uLmxvYWRzKChST09UL3BhdGgpLnJlYWRfdGV4dCgpLG9iamVjdF9wYWlyc19ob29rPXVuaXF1ZSkKU0NIRU1BPXJlYWRfY29uZmlnKCdjb25maWcvcG9uL2xlZGdlci12MS5qc29uJykKV09SS19QUk9GSUxFPXJlYWRfY29uZmlnKCdjb25maWcvcG9uL3dvcmstcHJvZmlsZS12MS5qc29uJykKTU9ERUxfRkFNSUxZPXJlYWRfY29uZmlnKCdjb25maWcvcG9uL21vZGVsLWZhbWlseS12MS5qc29uJykKQ09NTUFORFM9e3Jvd1sndGFnJ106cm93IGZvciByb3cgaW4gU0NIRU1BWydjb21tYW5kcyddfQpOQU1FUz17cm93WyduYW1lJ106cm93Wyd0YWcnXSBmb3Igcm93IGluIFNDSEVNQVsnY29tbWFuZHMnXX0KCmRlZiBjYW5vbmljYWwodmFsdWUpOgogICAgZGVmIHZpc2l0KHgpOgogICAgICAgIGlmIHggaXMgTm9uZSBvciBpc2luc3RhbmNlKHgsKHN0cixib29sKSk6cmV0dXJuCiAgICAgICAgaWYgdHlwZSh4KWlzIGludDoKICAgICAgICAgICAgaWYgbm90IC0oMTw8NjMpPD14PCgxPDw2NCk6cmFpc2UgVmFsdWVFcnJvcignaW50ZWdlciByYW5nZScpCiAgICAgICAgICAgIHJldHVybgogICAgICAgIGlmIGlzaW5zdGFuY2UoeCxsaXN0KToKICAgICAgICAgICAgZm9yIHYgaW4geDp2aXNpdCh2KQogICAgICAgICAgICByZXR1cm4KICAgICAgICBpZiBpc2luc3RhbmNlKHgsZGljdClhbmQgYWxsKGlzaW5zdGFuY2UoayxzdHIpZm9yIGsgaW4geCk6CiAgICAgICAgICAgIGZvciB2IGluIHgudmFsdWVzKCk6dmlzaXQodikKICAgICAgICAgICAgcmV0dXJuCiAgICAgICAgcmFpc2UgVmFsdWVFcnJvcigndW5zdXBwb3J0ZWQgY2Fub25pY2FsIHZhbHVlJykKICAgIHZpc2l0KHZhbHVlKQogICAgcmV0dXJuIGpzb24uZHVtcHModmFsdWUsZW5zdXJlX2FzY2lpPVRydWUsc2VwYXJhdG9ycz0oJywnLCc6Jyksc29ydF9rZXlzPVRydWUpLmVuY29kZSgpCgpkZWYgSCh0YWcsKnBhcnRzKToKICAgIGlmIGlzaW5zdGFuY2UodGFnLHN0cik6dGFnPXRhZy5lbmNvZGUoKQogICAgaD1oYXNobGliLnNoYTI1NihiJ1RSTk0tUE9OMVwwJytzdHJ1Y3QucGFjaygnPEgnLGxlbih0YWcpKSt0YWcpCiAgICBmb3IgcCBpbiBwYXJ0czpoLnVwZGF0ZShzdHJ1Y3QucGFjaygnPEknLGxlbihwKSkpO2gudXBkYXRlKHApCiAgICByZXR1cm4gaC5kaWdlc3QoKQpkZWYgZGV2ZWxvcG1lbnRfcGFyYW1ldGVycyhwb2xpY3k9ImxlZ2FjeS1maXJzdC10d28tdjMiKToKICAgIHBhcmFtcyA9IHJlYWRfY29uZmlnKCdjb25maWcvcG9uL2Rldm5ldC12MS5qc29uJykKICAgIGlmIHBvbGljeSA9PSAibGVnYWN5LWZpcnN0LXR3by12MyI6CiAgICAgICAgcmV0dXJuIHBhcmFtcwogICAgaWYgcG9saWN5ICE9ICJjbG9zZWQtcm91bmQtYWxsLWVsaWdpYmxlLW1pbi12MSI6CiAgICAgICAgcmFpc2UgVmFsdWVFcnJvcigiRVZBTFVBVElPTl9QT0xJQ1kiKQogICAgcnVsZSA9IHJlYWRfY29uZmlnKCdjb25maWcvcG9uL2V2YWx1YXRpb24tcm91bmQtdjEuanNvbicpCiAgICBpZiBydWxlWydpZCddICE9IHBvbGljeSBvciBydWxlWydwcm9kdWN0aW9uX2FjdGl2YXRpb24nXSBpcyBub3QgRmFsc2U6CiAgICAgICAgcmFpc2UgVmFsdWVFcnJvcigiRVZBTFVBVElPTl9QT0xJQ1kiKQogICAgcGFyYW1zLnVwZGF0ZShydWxlWydnZW5lc2lzX292ZXJyaWRlcyddKQogICAgcGFyYW1zWydldmFsdWF0aW9uX3BvbGljeV9oYXNoJ10gPSBIKCdldmFsdWF0aW9uLXBvbGljeScsIGNhbm9uaWNhbChydWxlKSkuaGV4KCkKICAgIHJldHVybiBwYXJhbXMKCiMgRXhwbGljaXQgcHJvY2Vzcy1zdGFydCBleHBlcmltZW50YWwgc2VsZWN0aW9uOyBuZXZlciBzd2l0Y2ggYSBydW5uaW5nIGxlZGdlciBvcgojIHJld3JpdGUgYW4gZXhpc3RpbmcgbmFtZXNwYWNlLiBUaGUgbmF0aXZlIENMSSByZXF1aXJlcyBpdHMgb3duIG1hdGNoaW5nIG9wdGlvbi4KUEFSQU1TPWRldmVsb3BtZW50X3BhcmFtZXRlcnMob3MuZW52aXJvbi5nZXQoJ1RSTk1fUE9OX0VWQUxVQVRJT05fUE9MSUNZJywgJ2xlZ2FjeS1maXJzdC10d28tdjMnKSkKTkVUV09SSz1IKCduZXR3b3JrJyxQQVJBTVNbJ2NoYWluX2xhYmVsJ10uZW5jb2RlKCkpClBBUkFNRVRFUl9IQVNIPUgoJ3BhcmFtZXRlcnMnLGNhbm9uaWNhbChQQVJBTVMpLGNhbm9uaWNhbChTQ0hFTUEpLGNhbm9uaWNhbChXT1JLX1BST0ZJTEUpLGNhbm9uaWNhbChNT0RFTF9GQU1JTFkpKQoKZGVmIHU2NChuKToKICAgIGlmIHR5cGUobilpcyBub3QgaW50IG9yIG5vdCAwPD1uPDE8PDY0OnJhaXNlIFZhbHVlRXJyb3IoJ3U2NCByYW5nZScpCiAgICByZXR1cm4gc3RydWN0LnBhY2soJzxRJyxuKQoKZGVmIGZpeGVkKGgpOgogICAgaWYgaXNpbnN0YW5jZShoLHN0cik6CiAgICAgICAgaWYgbGVuKGgpIT02NCBvciBoIT1oLmxvd2VyKCk6cmFpc2UgVmFsdWVFcnJvcignaGFzaCBlbmNvZGluZycpCiAgICAgICAgaD1ieXRlcy5mcm9taGV4KGgpCiAgICBpZiBub3QgaXNpbnN0YW5jZShoLGJ5dGVzKW9yIGxlbihoKSE9MzI6cmFpc2UgVmFsdWVFcnJvcignaGFzaCBzaXplJykKICAgIHJldHVybiBoCgpkZWYgaGVhZGVyX2VuY29kZShoKToKICAgIGlmIHNldChoKSE9e3hbJ25hbWUnXWZvciB4IGluIFNDSEVNQVsnaGVhZGVyJ119OnJhaXNlIFZhbHVlRXJyb3IoJ2hlYWRlciBmaWVsZHMnKQogICAgcmV0dXJuIGInUE5IMScrc3RydWN0LnBhY2soJzxIJywxKStiJycuam9pbihmaXhlZChoW2ZbJ25hbWUnXV0pIGlmIGZbJ3R5cGUnXT09J2hhc2gzMicgZWxzZSB1NjQoaFtmWyduYW1lJ11dKSBmb3IgZiBpbiBTQ0hFTUFbJ2hlYWRlciddKQoKZGVmIGhlYWRlcl9kZWNvZGUoYik6CiAgICBpZiBsZW4oYikhPTMxODpyYWlzZSBWYWx1ZUVycm9yKCdMRU5HVEgnKQogICAgaWYgYls6Nl0hPWInUE5IMVx4MDFceDAwJzpyYWlzZSBWYWx1ZUVycm9yKCdWRVJTSU9OJykKICAgIG91dD17fTtwb3M9NgogICAgZm9yIGYgaW4gU0NIRU1BWydoZWFkZXInXToKICAgICAgICBuPTMyIGlmIGZbJ3R5cGUnXT09J2hhc2gzMicgZWxzZSA4CiAgICAgICAgb3V0W2ZbJ25hbWUnXV09Yltwb3M6cG9zK25dIGlmIG49PTMyIGVsc2Ugc3RydWN0LnVucGFja19mcm9tKCc8UScsYixwb3MpWzBdO3Bvcys9bgogICAgcmV0dXJuIG91dAoKZGVmIHBheWxvYWRfZW5jb2RlKHRhZyxmaWVsZHMpOgogICAgaWYgdGFnIG5vdCBpbiBDT01NQU5EUzpyYWlzZSBWYWx1ZUVycm9yKCdWRVJTSU9OJykKICAgIHNjaGVtYT1DT01NQU5EU1t0YWddWydwYXlsb2FkJ10KICAgIGlmIHNldChmaWVsZHMpIT17ZlsnbmFtZSddZm9yIGYgaW4gc2NoZW1hfTpyYWlzZSBWYWx1ZUVycm9yKCdwYXlsb2FkIGZpZWxkcycpCiAgICBvdXQ9YicnCiAgICBmb3IgZiBpbiBzY2hlbWE6CiAgICAgICAgdj1maWVsZHNbZlsnbmFtZSddXTtraW5kPWZbJ3R5cGUnXQogICAgICAgIGlmIGtpbmQ9PSdoYXNoMzInOm91dCs9Zml4ZWQodikKICAgICAgICBlbGlmIGtpbmQ9PSd1NjQnOm91dCs9dTY0KHYpCiAgICAgICAgZWxpZiBraW5kPT0nc2lnNjQnOgogICAgICAgICAgICBpZiBsZW4odikhPTY0OnJhaXNlIFZhbHVlRXJyb3IoJ3NpZ25hdHVyZSBsZW5ndGgnKQogICAgICAgICAgICBvdXQrPXYKICAgICAgICBlbGlmIGtpbmQ9PSdhbGxvY2F0aW9uMTYnOgogICAgICAgICAgICBpZiBub3QgMTw9bGVuKHYpPD0xNiBvciBbeFswXWZvciB4IGluIHZdIT1zb3J0ZWQoc2V0KHhbMF1mb3IgeCBpbiB2KSk6cmFpc2UgVmFsdWVFcnJvcignYWxsb2NhdGlvbiBvcmRlcmluZy9jb3VudCcpCiAgICAgICAgICAgIG91dCs9Ynl0ZXMoW2xlbih2KV0pK2InJy5qb2luKGZpeGVkKGNpZCkrdTY0KHNjb3JlKWZvciBjaWQsc2NvcmUgaW4gdikKICAgICAgICBlbGlmIGtpbmQ9PSdwcm9vZjgnOgogICAgICAgICAgICBpZiBsZW4odik+ODpyYWlzZSBWYWx1ZUVycm9yKCdMSU1JVCcpCiAgICAgICAgICAgIG91dCs9Ynl0ZXMoW2xlbih2KV0pK2InJy5qb2luKGZpeGVkKHgpZm9yIHggaW4gdikKICAgICAgICBlbHNlOnJhaXNlIFZhbHVlRXJyb3IoJ3Vua25vd24gZmllbGQgdHlwZScpCiAgICByZXR1cm4gb3V0CgpkZWYgcGF5bG9hZF9kZWNvZGUodGFnLGIpOgogICAgaWYgdGFnIG5vdCBpbiBDT01NQU5EUzpyYWlzZSBWYWx1ZUVycm9yKCdWRVJTSU9OJykKICAgIHBvcz0wO2ZpZWxkcz17fQogICAgZm9yIGYgaW4gQ09NTUFORFNbdGFnXVsncGF5bG9hZCddOgogICAgICAgIGtpbmQ9ZlsndHlwZSddCiAgICAgICAgaWYga2luZD09J2FsbG9jYXRpb24xNic6CiAgICAgICAgICAgIGlmIHBvcz09bGVuKGIpb3Igbm90IDE8PWJbcG9zXTw9MTY6cmFpc2UgVmFsdWVFcnJvcignTElNSVQnKQogICAgICAgICAgICBjb3VudD1iW3Bvc107cG9zKz0xO2VuZD1wb3MrNDAqY291bnQKICAgICAgICAgICAgaWYgZW5kPmxlbihiKTpyYWlzZSBWYWx1ZUVycm9yKCdMRU5HVEgnKQogICAgICAgICAgICB2PVsoYltwOnArMzJdLHN0cnVjdC51bnBhY2tfZnJvbSgnPFEnLGIscCszMilbMF0pZm9yIHAgaW4gcmFuZ2UocG9zLGVuZCw0MCldO3Bvcz1lbmQKICAgICAgICAgICAgaWYgW3hbMF1mb3IgeCBpbiB2XSE9c29ydGVkKHNldCh4WzBdZm9yIHggaW4gdikpOnJhaXNlIFZhbHVlRXJyb3IoJ05PTkNBTk9OSUNBTCcpCiAgICAgICAgZWxpZiBraW5kPT0ncHJvb2Y4JzoKICAgICAgICAgICAgaWYgcG9zPT1sZW4oYilvciBiW3Bvc10+ODpyYWlzZSBWYWx1ZUVycm9yKCdMSU1JVCcpCiAgICAgICAgICAgIGNvdW50PWJbcG9zXTtwb3MrPTE7ZW5kPXBvcyszMipjb3VudAogICAgICAgICAgICBpZiBlbmQ+bGVuKGIpOnJhaXNlIFZhbHVlRXJyb3IoJ0xFTkdUSCcpCiAgICAgICAgICAgIHY9W2JbcDpwKzMyXWZvciBwIGluIHJhbmdlKHBvcyxlbmQsMzIpXTtwb3M9ZW5kCiAgICAgICAgZWxzZToKICAgICAgICAgICAgbj17J2hhc2gzMic6MzIsJ3NpZzY0Jzo2NCwndTY0Jzo4fVtraW5kXTtlbmQ9cG9zK24KICAgICAgICAgICAgaWYgZW5kPmxlbihiKTpyYWlzZSBWYWx1ZUVycm9yKCdMRU5HVEgnKQogICAgICAgICAgICB2PXN0cnVjdC51bnBhY2tfZnJvbSgnPFEnLGIscG9zKVswXWlmIGtpbmQ9PSd1NjQnZWxzZSBiW3BvczplbmRdO3Bvcz1lbmQKICAgICAgICBmaWVsZHNbZlsnbmFtZSddXT12CiAgICBpZiBwb3MhPWxlbihiKTpyYWlzZSBWYWx1ZUVycm9yKCdMRU5HVEgnKQogICAgcmV0dXJuIGZpZWxkcwoKZGVmIHR4X3Vuc2lnbmVkKG5ldHdvcmssc2VuZGVyLG5vbmNlLGV4cGlyeSxmZWVfbGltaXQsdGFnLGZpZWxkcyk6CiAgICBpZiBub25jZT09MCBvciBmZWVfbGltaXQ+UEFSQU1TWydtYXhfZmVlX2xpbWl0J106cmFpc2UgVmFsdWVFcnJvcignTk9OQ0FOT05JQ0FMJykKICAgIHA9cGF5bG9hZF9lbmNvZGUodGFnLGZpZWxkcykKICAgIHJldHVybiBiJ1BOWDEnK2ZpeGVkKG5ldHdvcmspK2ZpeGVkKHNlbmRlcikrdTY0KG5vbmNlKSt1NjQoZXhwaXJ5KSt1NjQoZmVlX2xpbWl0KStieXRlcyhbdGFnXSkrc3RydWN0LnBhY2soJzxIJyxsZW4ocCkpK3AKCmRlZiB0eF9kZWNvZGUoYik6CiAgICBpZiBsZW4oYik+UEFSQU1TWydtYXhfdHJhbnNhY3Rpb25fYnl0ZXMnXTpyYWlzZSBWYWx1ZUVycm9yKCdMSU1JVCcpCiAgICBpZiBsZW4oYik8MTU5OnJhaXNlIFZhbHVlRXJyb3IoJ0xFTkdUSCcpCiAgICBpZiBiWzo0XSE9YidQTlgxJzpyYWlzZSBWYWx1ZUVycm9yKCdWRVJTSU9OJykKICAgIG5vbmNlLGV4cGlyeSxmZWVfbGltaXQ9c3RydWN0LnVucGFja19mcm9tKCc8UVFRJyxiLDY4KTt0YWc9Yls5Ml07bj1zdHJ1Y3QudW5wYWNrX2Zyb20oJzxIJyxiLDkzKVswXQogICAgaWYgbGVuKGIpIT0xNTkrbjpyYWlzZSBWYWx1ZUVycm9yKCdMRU5HVEgnKQogICAgaWYgbm9uY2U9PTAgb3IgZmVlX2xpbWl0PlBBUkFNU1snbWF4X2ZlZV9saW1pdCddOnJhaXNlIFZhbHVlRXJyb3IoJ05PTkNBTk9OSUNBTCcpCiAgICBmPXBheWxvYWRfZGVjb2RlKHRhZyxiWzk1Ojk1K25dKQogICAgcmV0dXJuIGRpY3QobmV0d29yaz1iWzQ6MzZdLHNlbmRlcj1iWzM2OjY4XSxub25jZT1ub25jZSxleHBpcnk9ZXhwaXJ5LGZlZV9saW1pdD1mZWVfbGltaXQsdGFnPXRhZyxmaWVsZHM9ZixzaWduYXR1cmU9YlstNjQ6XSx1bnNpZ25lZD1iWzotNjRdKQoKZGVmIHN0YXRlX3Jvb3QodmFsdWVzKToKICAgIGlmIGxlbih2YWx1ZXMpPlBBUkFNU1snbWF4X3N0YXRlX2tleXMnXTpyYWlzZSBWYWx1ZUVycm9yKCdMSU1JVCcpCiAgICBub2Rlcz17fQogICAgZm9yIGtleSx2YWx1ZSBpbiB2YWx1ZXMuaXRlbXMoKToKICAgICAgICBpZiBpc2luc3RhbmNlKGtleSxzdHIpOmtleT1rZXkuZW5jb2RlKCkKICAgICAgICBpZiBub3QgaXNpbnN0YW5jZSh2YWx1ZSxieXRlcyk6dmFsdWU9Y2Fub25pY2FsKHZhbHVlKQogICAgICAgIGlmIGxlbihrZXkpPjE2MCBvciBsZW4odmFsdWUpPjQwOTY6cmFpc2UgVmFsdWVFcnJvcignTElNSVQnKQogICAgICAgIGluZGV4PWludC5mcm9tX2J5dGVzKEgoJ3N0YXRlLWtleScsa2V5KSwnYmlnJykKICAgICAgICBpZiBpbmRleCBpbiBub2RlczpyYWlzZSBWYWx1ZUVycm9yKCdjb2xsaXNpb24nKQogICAgICAgIG5vZGVzW2luZGV4XT1IKCdzdGF0ZS1sZWFmJyxrZXksdmFsdWUpCiAgICBlbXB0eT1IKCdzdGF0ZS1lbXB0eScpCiAgICAjIEJvdHRvbS11cCBieSBpbnRlZ2VyIHBhdGggaXMgaW5kZXBlbmRlbnQgb2YgUnVzdCdzIHRvcC1kb3duIHBhcnRpdGlvbiBpbXBsZW1lbnRhdGlvbi4KICAgIGZvciBfIGluIHJhbmdlKDI1Nik6CiAgICAgICAgcGFyZW50cz17fQogICAgICAgIGZvciBpbmRleCBpbiB7aT4+MSBmb3IgaSBpbiBub2Rlc306CiAgICAgICAgICAgIHBhcmVudHNbaW5kZXhdPUgoJ3N0YXRlLW5vZGUnLG5vZGVzLmdldChpbmRleCoyLGVtcHR5KSxub2Rlcy5nZXQoaW5kZXgqMisxLGVtcHR5KSkKICAgICAgICBub2Rlcz1wYXJlbnRzO2VtcHR5PUgoJ3N0YXRlLW5vZGUnLGVtcHR5LGVtcHR5KQogICAgcmV0dXJuIG5vZGVzLmdldCgwLGVtcHR5KQoKZGVmIHNlcXVlbmNlX3Jvb3QodGFnLGl0ZW1zKToKICAgIGxlYXZlcz1bSCh0YWcrJy1sZWFmJyx1NjQoaSksYilmb3IgaSxiIGluIGVudW1lcmF0ZShpdGVtcyldCiAgICBpZiBub3QgbGVhdmVzOnJldHVybiBIKHRhZysnLWVtcHR5JykKICAgIHdoaWxlIGxlbihsZWF2ZXMpPjE6CiAgICAgICAgaWYgbGVuKGxlYXZlcyklMjpsZWF2ZXMuYXBwZW5kKGxlYXZlc1stMV0pCiAgICAgICAgbGVhdmVzPVtIKHRhZysnLW5vZGUnLGEsYilmb3IgYSxiIGluIHppcChsZWF2ZXNbOjoyXSxsZWF2ZXNbMTo6Ml0pXQogICAgcmV0dXJuIGxlYXZlc1swXQoKZGVmIGFsbG9jYXRpb25fbGVhZihjb250cmlidXRpb24scGF5ZWUsc2NvcmUpOnJldHVybiBIKCdhbGxvY2F0aW9uLWxlYWYnLGZpeGVkKGNvbnRyaWJ1dGlvbiksZml4ZWQocGF5ZWUpLHU2NChzY29yZSkpCmRlZiBhbGxvY2F0aW9uX3Jvb3RfYW5kX3Byb29mcyhyb3dzKToKICAgIGlmIGxlbihyb3dzKT4yNTYgb3Igbm90IHJvd3M6cmFpc2UgVmFsdWVFcnJvcignYWxsb2NhdGlvbiBjb3VudCcpCiAgICByb3dzPXNvcnRlZChyb3dzLGtleT1sYW1iZGEgcjpyWzBdKTtsZWF2ZXM9W2FsbG9jYXRpb25fbGVhZigqcilmb3IgciBpbiByb3dzXTtwcm9vZnM9W1tdZm9yIF8gaW4gbGVhdmVzXTtncm91cHM9W1tpXWZvciBpIGluIHJhbmdlKGxlbihsZWF2ZXMpKV0KICAgIHdoaWxlIGxlbihsZWF2ZXMpPjE6CiAgICAgICAgaWYgbGVuKGxlYXZlcyklMjpsZWF2ZXMuYXBwZW5kKGxlYXZlc1stMV0pO2dyb3Vwcy5hcHBlbmQoW10pCiAgICAgICAgb3V0PVtdO25ld2dyb3Vwcz1bXQogICAgICAgIGZvciBpIGluIHJhbmdlKDAsbGVuKGxlYXZlcyksMik6CiAgICAgICAgICAgIGEsYj1sZWF2ZXNbaTppKzJdCiAgICAgICAgICAgIGZvciBtZW1iZXIgaW4gZ3JvdXBzW2ldOnByb29mc1ttZW1iZXJdLmFwcGVuZChiKQogICAgICAgICAgICBmb3IgbWVtYmVyIGluIGdyb3Vwc1tpKzFdOnByb29mc1ttZW1iZXJdLmFwcGVuZChhKQogICAgICAgICAgICAjIFNvcnRlZCBwYWlycyBtYWtlIGluY2x1c2lvbiBwcm9vZiBvcmRlci1pbmRlcGVuZGVudCwgbm90IGFsbG9jYXRpb24gb3JkZXItZGVwZW5kZW50LgogICAgICAgICAgICBvdXQuYXBwZW5kKEgoJ2FsbG9jYXRpb24tbm9kZScsbWluKGEsYiksbWF4KGEsYikpKTtuZXdncm91cHMuYXBwZW5kKGdyb3Vwc1tpXStncm91cHNbaSsxXSkKICAgICAgICBsZWF2ZXM9b3V0O2dyb3Vwcz1uZXdncm91cHMKICAgIHJldHVybiBsZWF2ZXNbMF0se3Jvd1swXTpwcm9vZiBmb3Igcm93LHByb29mIGluIHppcChyb3dzLHByb29mcyl9CmRlZiBhbGxvY2F0aW9uX2NoZWNrKGxlYWYscHJvb2Yscm9vdCk6CiAgICBpZiBsZW4ocHJvb2YpPjg6cmV0dXJuIEZhbHNlCiAgICBmb3Igc2libGluZyBpbiBwcm9vZjpsZWFmPUgoJ2FsbG9jYXRpb24tbm9kZScsbWluKGxlYWYsc2libGluZyksbWF4KGxlYWYsc2libGluZykpCiAgICByZXR1cm4gbGVhZj09cm9vdAo='
PLAN = {
    "schema": "trnm-w1-cloud-preregistered-boundaries-20261207-v1",
    "families": ["zero", "identity_nonzero"],
    "targets": ["7f" + "ff" * 31, "07" + "ff" * 31],
    "samples_per_family_target": 4,
    "forged_cases": 16,
    "max_hash_trials_per_case": 100000,
    "same_task_fresh_challenges": 4,
    "product_correctness_target": "ff" * 32,
    "product_correctness_target_is_branch_admission": False,
    "wall_seconds_limit": 240,
    "required": ["16 from-zero constructions without calling W1 prove/evaluate",
                 "16 cheap-filter passes and exact full TRANSCRIPT refusals",
                 "4 distinct valid transcripts with the same exact AB product"],
    "timings": "Python scalar only; native Rust skips product correction after trace mismatch and has a different cost",
    "ratio_or_hardness_acceptance_threshold": None,
    "native_node_executed": False,
    "wan_executed": False,
    "operator_independence_established": False,
    "hardness_qualified": False,
    "post_quantum_qualified": False,
    "production_activation": False,
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def original_module(report):
    raw_w = base64.b64decode(WORK_BASE64, validate=True)
    raw_h = base64.b64decode(WIRE_BASE64, validate=True)
    assert hashlib.sha256(raw_w).hexdigest() == WORK_SHA256
    assert hashlib.sha256(raw_h).hexdigest() == WIRE_SHA256
    tree = ast.parse(raw_h.decode(), filename="pinned_contract_wire.py")
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "H"]
    assert len(functions) == 1
    h_source = ast.get_source_segment(raw_h.decode(), functions[0])
    report["H_function_source_sha256"] = hashlib.sha256(h_source.encode()).hexdigest()
    wire = types.ModuleType("contract_wire")
    wire.hashlib, wire.struct = hashlib, struct
    # Execute the exact original H AST, not unrelated configuration loading.
    exec(compile(ast.Module(body=functions, type_ignores=[]), "pinned_contract_wire.py", "exec"), wire.__dict__)
    sys.modules["contract_wire"] = wire
    work = types.ModuleType("pinned_work_oracle")
    exec(compile(raw_w, "pinned_work_oracle.py", "exec"), work.__dict__)
    return work


def capture_failure(record, error):
    record.update(status="FAIL", error=type(error).__name__ + ": " + str(error),
                  traceback=traceback.format_exc())


def run(report):
    w = original_module(report)
    report["proof_bytes"] = w.PROOF_BYTES
    started = time.monotonic_ns()
    for family in PLAN["families"]:
        for target_hex in PLAN["targets"]:
            for sample in range(PLAN["samples_per_family_target"]):
                row = {"family": family, "target": target_hex, "sample": sample,
                       "status": "STARTED", "honest_trace_needed_for_forgery": False}
                report["forged_cases"].append(row)
                try:
                    if time.monotonic_ns() - started > 240 * 10**9:
                        raise TimeoutError("original campaign limit exhausted")
                    t = time.process_time_ns()
                    if family == "zero":
                        a, b = [0] * w.CELLS, [0] * w.CELLS
                    else:
                        a = [int(i == j) for i in range(w.N) for j in range(w.N)]
                        b = [(i * 7919 + 17) % w.Q for i in range(w.CELLS)]
                    # For both declared families C=B, without producing a W1 trace.
                    task = w.task_id(a, b)
                    prefix = b"PNW1" + w.field_bytes(a) + w.field_bytes(b) + w.field_bytes(b)
                    challenge = w.H("audit-cloud-20261207-context", family.encode(), bytes.fromhex(target_hex), struct.pack("<Q", sample))
                    target = bytes.fromhex(target_hex)
                    setup_ns = time.process_time_ns() - t
                    t = time.process_time_ns()
                    trace = None
                    for nonce in range(PLAN["max_hash_trials_per_case"]):
                        proposed = w.H("audit-cloud-20261207-false-trace", challenge, struct.pack("<Q", nonce))
                        ticket = w.H("ticket", challenge, proposed)
                        if ticket <= target:
                            trace = proposed
                            break
                    if trace is None:
                        raise RuntimeError("original false-trace search budget exhausted")
                    proof = prefix + trace
                    search_ns = time.process_time_ns() - t
                    row.update(task=task.hex(), challenge=challenge.hex(), hash_trials=nonce + 1,
                               trace=trace.hex(), ticket=ticket.hex(), proof_sha256=hashlib.sha256(proof).hexdigest(),
                               setup_cpu_ns=setup_ns, search_and_assembly_cpu_ns=search_ns,
                               complete_from_zero_construction_cpu_ns=setup_ns + search_ns)
                    t = time.process_time_ns()
                    checked = w.precheck(challenge, task, target, proof)
                    row["precheck_cpu_ns"] = time.process_time_ns() - t
                    row["cheap_filter_passed"] = checked[3] == ticket
                    t = time.process_time_ns()
                    try:
                        w.verify(challenge, task, target, proof)
                    except ValueError as error:
                        outcome = str(error)
                    else:
                        outcome = "ACCEPTED"
                    row["complete_scalar_rejection_cpu_ns"] = time.process_time_ns() - t
                    row["full_result"] = outcome
                    if not row["cheap_filter_passed"] or outcome != "TRANSCRIPT":
                        raise AssertionError("cheap-filter/full-verifier boundary changed")
                    row["status"] = "PASS_BOUNDARY"
                except Exception as error:
                    capture_failure(row, error)
    a = [int(i == j) for i in range(w.N) for j in range(w.N)]
    b = [(i * 7919 + 17) % w.Q for i in range(w.CELLS)]
    task = w.task_id(a, b)
    for sample in range(PLAN["same_task_fresh_challenges"]):
        row = {"sample": sample, "status": "STARTED"}
        report["same_task_fresh_challenges"].append(row)
        try:
            challenge = w.H("audit-cloud-20261207-valid-challenge", struct.pack("<Q", sample))
            proof = w.prove(challenge, a, b)
            _, product = w.verify(challenge, task, bytes.fromhex(PLAN["product_correctness_target"]), proof)
            if product != b:
                raise AssertionError("verified product differs from exact AB")
            row.update(status="PASS_BOUNDARY", challenge=challenge.hex(), trace=proof[-32:].hex(),
                       product_sha256=hashlib.sha256(w.field_bytes(product)).hexdigest(), complete_product_equals_AB=True)
        except Exception as error:
            capture_failure(row, error)
    report["elapsed_wall_ns"] = time.monotonic_ns() - started
    valid = all(r["status"] == "PASS_BOUNDARY" for r in report["same_task_fresh_challenges"])
    if valid:
        report["unique_traces"] = len({r["trace"] for r in report["same_task_fresh_challenges"]})
        report["unique_useful_products"] = len({r["product_sha256"] for r in report["same_task_fresh_challenges"]})
    report["finite_boundary_checks_passed"] = (
        len(report["forged_cases"]) == 16 and all(r["status"] == "PASS_BOUNDARY" for r in report["forged_cases"])
        and valid and report.get("unique_traces") == 4 and report.get("unique_useful_products") == 1
        and report["elapsed_wall_ns"] <= 240 * 10**9)


def main():
    out = Path("result.json")
    if out.exists():
        raise FileExistsError("result.json exists; original observations are never overwritten")
    report = {"schema": "trnm-w1-cloud-oracle-audit-20261207-v1", "source_commit": SOURCE_COMMIT,
              "started_at_utc": datetime.now(timezone.utc).isoformat(),
              "python": platform.python_version(), "platform": platform.platform(),
              "source_sha256": {"formal/pon-nakamoto-v1/work_oracle.py": WORK_SHA256,
                                "formal/pon-nakamoto-v1/contract_wire.py": WIRE_SHA256},
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "preregistration": PLAN, "preregistration_sha256": hashlib.sha256(canonical(PLAN)).hexdigest(),
              "source_scope": "Exact embedded work_oracle.py and extracted original H; no other ledger/config/Rust/WAN code executed",
              "forged_cases": [], "same_task_fresh_challenges": [], "finite_boundary_checks_passed": False,
              "hardness_qualified": False, "quantum_security_qualified": False,
              "native_node_executed": False, "production_activation": False}
    try:
        run(report)
    except Exception as error:
        report.update(fatal_error=type(error).__name__ + ": " + str(error), traceback=traceback.format_exc())
    report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    with out.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    print(json.dumps({"artifact": "result.json", "finite_boundary_checks_passed": report["finite_boundary_checks_passed"],
                      "forged_cases": len(report["forged_cases"]), "hardness_qualified": False,
                      "native_node_executed": False}, sort_keys=True))
    if not report["finite_boundary_checks_passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
