# Ordinary Node borrowed reconnect peer-address consumer (selected, Linux x86-64)

The optional feature hia-socket-peer-addr-native with explicit environment
TRNM_SOCKET_PEER_ADDR_PROFILE=selfhost selects exactly the existing ordinary
Node reconnect's peer-address query. The default branch calls the unchanged
std TcpStream::peer_addr. Absolute deadline checks, original connect_timeout,
the following TCP_NODELAY call, retry order, authentication and socket
ownership remain unchanged. Other Node peer_addr test assertions, public
V2/V3, PQ/TLS, listener/accept, and transport payload handling are unchanged.

The adapter borrows a typed TCP stream and retains the live descriptor for one
getpeername only. It validates the exact HIA request [1,52,128,4,0,0,0,0],
separately guarded aligned sockaddr storage and native 32-bit socklen,
readonly input/output/state canaries, exact IPv4/IPv6 result fields and
raw errno with no retry. Contract damage is InvalidData with fixed diagnostic,
never default fallback. The ordinary TCP domain is actual IPv4/IPv6; unknown
raw family diagnostics retain kind/message but do not claim std's private
error object identity. No fd opened/closed/duplicated by the adapter.

The namespaced two-member static archive binds the exact independently
qualified prior E3 object before symbol rename and one minimal x64 transport.
It is selected only for an exact x64 host and target with explicit profile;
feature without profile, profile without feature, invalid profile, source or
archive mismatch and unsupported target fail closed. Existing NDS/M04/FIONBIO
and TCP_NODELAY/peer AArch64 standalone evidence is not physical ARM or
ordinary ARM qualification.

The bounded actual Rust adapter and ordinary real loopback helper tests
preserve IPv4/IPv6, old clone data lifetime, new reconnect data and nodelay
order, original read timeout, raw errors and exact malformed-output rejection.
This is not whole-Node runtime, end-to-end production, or retirement evidence.
Shared consumer/build sources require regeneration of their existing source
manifests and M15 carrier bindings before external integration.
