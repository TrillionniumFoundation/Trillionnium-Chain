//! Standalone transport tests linked only to the genuine pinned HIA object.
//! The original module retains the captured active main.rs functions.
//! Wide typed frames are not journal-file acceptance claims.

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs"]
mod audit_provenance;

use audit_provenance::{project, ProvenanceField};
use std::collections::BTreeSet;

const FIELDS: [ProvenanceField; 3] = [
    ProvenanceField::ProviderRequestId,
    ProvenanceField::AgentProtocol,
    ProvenanceField::ComplianceProfile,
];
const WHITE: [u32; 25] = [
    9, 10, 11, 12, 13, 32, 0x85, 0xa0, 0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005,
    0x2006, 0x2007, 0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000,
];
const FILLER: [u32; 21] = [
    0xfeff, 0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x061c, 0x2060, 0x2061, 0x2062, 0x2063, 0x2064,
    0x2066, 0x2067, 0x2068, 0x2069, 0x00ad, 0x034f, 0x180e, 0xfe0e, 0xfe0f,
];
const PROTOCOL_ALIASES: &[&str] = &[
    "a2a",
    "a2ahttp",
    "a2ahttpv",
    "a2ajsonrpc",
    "a2ajsonrpcv",
    "a2ajsonrpcv1",
    "a2ajsonrpcv2",
    "a2aoverhttp",
    "a2aoverhttpv",
    "a2aoverjsonrpc",
    "a2aoverjsonrpcv",
    "a2aoverjsonrpcv1",
    "a2aoverjsonrpcv2",
    "a2aoversse",
    "a2aoverssev",
    "a2aoverssev1",
    "a2aoverssev2",
    "a2aoverstdio",
    "a2aoverstdiov",
    "a2aoverstdiov1",
    "a2aoverstdiov2",
    "a2aoverstreamablehttp",
    "a2aoverstreamablehttpv",
    "a2aoverstreamablehttpv1",
    "a2aoverstreamablehttpv2",
    "a2aoverwebsocket",
    "a2aoverwebsockets",
    "a2aoverwebsocketsv",
    "a2aoverwebsocketv",
    "a2aoverws",
    "a2aoverwsv",
    "a2aprotocol",
    "a2asse",
    "a2assev",
    "a2assev1",
    "a2assev2",
    "a2astdio",
    "a2astdiov",
    "a2astdiov1",
    "a2astdiov2",
    "a2astreamablehttp",
    "a2astreamablehttpv",
    "a2astreamablehttpv1",
    "a2astreamablehttpv2",
    "a2av",
    "a2av1",
    "a2av2",
    "a2awebsocket",
    "a2awebsockets",
    "a2awebsocketsv",
    "a2awebsocketv",
    "a2aws",
    "a2awsv",
    "agent2agent",
    "agent2agenthttp",
    "agent2agenthttpv",
    "agent2agentjsonrpc",
    "agent2agentjsonrpcv",
    "agent2agentjsonrpcv1",
    "agent2agentjsonrpcv2",
    "agent2agentoverwebsocket",
    "agent2agentoverwebsockets",
    "agent2agentoverwebsocketsv",
    "agent2agentoverwebsocketv",
    "agent2agentprotocol",
    "agent2agentprotocolhttp",
    "agent2agentprotocolhttpv",
    "agent2agentprotocoljsonrpc",
    "agent2agentprotocoljsonrpcv",
    "agent2agentprotocoljsonrpcv1",
    "agent2agentprotocoljsonrpcv2",
    "agent2agentprotocoloverwebsocket",
    "agent2agentprotocoloverwebsockets",
    "agent2agentprotocoloverwebsocketsv",
    "agent2agentprotocoloverwebsocketv",
    "agent2agentprotocolstdio",
    "agent2agentprotocolstdiov",
    "agent2agentprotocolstdiov1",
    "agent2agentprotocolstdiov2",
    "agent2agentprotocolv",
    "agent2agentprotocolv1",
    "agent2agentprotocolv2",
    "agent2agentprotocolwebsocket",
    "agent2agentprotocolwebsockets",
    "agent2agentprotocolwebsocketsv",
    "agent2agentprotocolwebsocketv",
    "agent2agentstdio",
    "agent2agentstdiov",
    "agent2agentstdiov1",
    "agent2agentstdiov2",
    "agent2agentstreamablehttp",
    "agent2agentstreamablehttpv",
    "agent2agentstreamablehttpv1",
    "agent2agentstreamablehttpv2",
    "agent2agentv",
    "agent2agentv1",
    "agent2agentv2",
    "agent2agentwebsocket",
    "agent2agentwebsockets",
    "agent2agentwebsocketsv",
    "agent2agentwebsocketv",
    "agenttoagent",
    "agenttoagenthttp",
    "agenttoagenthttpv",
    "agenttoagentjsonrpc",
    "agenttoagentjsonrpcv",
    "agenttoagentjsonrpcv1",
    "agenttoagentjsonrpcv2",
    "agenttoagentoverwebsocket",
    "agenttoagentoverwebsockets",
    "agenttoagentoverwebsocketsv",
    "agenttoagentoverwebsocketv",
    "agenttoagentprotocol",
    "agenttoagentprotocolhttp",
    "agenttoagentprotocolhttpv",
    "agenttoagentprotocoljsonrpc",
    "agenttoagentprotocoljsonrpcv",
    "agenttoagentprotocoljsonrpcv1",
    "agenttoagentprotocoljsonrpcv2",
    "agenttoagentprotocoloverwebsocket",
    "agenttoagentprotocoloverwebsockets",
    "agenttoagentprotocoloverwebsocketsv",
    "agenttoagentprotocoloverwebsocketv",
    "agenttoagentprotocolstdio",
    "agenttoagentprotocolstdiov",
    "agenttoagentprotocolstdiov1",
    "agenttoagentprotocolstdiov2",
    "agenttoagentprotocolv",
    "agenttoagentprotocolv1",
    "agenttoagentprotocolv2",
    "agenttoagentprotocolwebsocket",
    "agenttoagentprotocolwebsockets",
    "agenttoagentprotocolwebsocketsv",
    "agenttoagentprotocolwebsocketv",
    "agenttoagentstdio",
    "agenttoagentstdiov",
    "agenttoagentstdiov1",
    "agenttoagentstdiov2",
    "agenttoagentstreamablehttp",
    "agenttoagentstreamablehttpv",
    "agenttoagentstreamablehttpv1",
    "agenttoagentstreamablehttpv2",
    "agenttoagentv",
    "agenttoagentv1",
    "agenttoagentv2",
    "agenttoagentwebsocket",
    "agenttoagentwebsockets",
    "agenttoagentwebsocketsv",
    "agenttoagentwebsocketv",
    "anthropicmcp",
    "anthropicmcphttp",
    "anthropicmcphttpv",
    "anthropicmcpoverhttp",
    "anthropicmcpoverhttpv",
    "anthropicmcpoversse",
    "anthropicmcpoverssev",
    "anthropicmcpoverstreamablehttp",
    "anthropicmcpoverstreamablehttpv",
    "anthropicmcpoverwebsocket",
    "anthropicmcpoverwebsockets",
    "anthropicmcpoverwebsocketsv",
    "anthropicmcpoverwebsocketv",
    "anthropicmcpprotocol",
    "anthropicmcpsse",
    "anthropicmcpssev",
    "anthropicmcpstreamablehttp",
    "anthropicmcpstreamablehttpv",
    "anthropicmcpwebsocket",
    "anthropicmcpwebsockets",
    "anthropicmcpwebsocketsv",
    "anthropicmcpwebsocketv",
    "anthropicmodelcontextprotocol",
    "anthropicmodelcontextprotocolhttp",
    "anthropicmodelcontextprotocolhttpv",
    "anthropicmodelcontextprotocoloverhttp",
    "anthropicmodelcontextprotocoloverhttpv",
    "anthropicmodelcontextprotocoloversse",
    "anthropicmodelcontextprotocoloverssev",
    "anthropicmodelcontextprotocoloverstreamablehttp",
    "anthropicmodelcontextprotocoloverstreamablehttpv",
    "anthropicmodelcontextprotocoloverwebsocket",
    "anthropicmodelcontextprotocoloverwebsockets",
    "anthropicmodelcontextprotocoloverwebsocketsv",
    "anthropicmodelcontextprotocoloverwebsocketv",
    "anthropicmodelcontextprotocolsse",
    "anthropicmodelcontextprotocolssev",
    "anthropicmodelcontextprotocolstreamablehttp",
    "anthropicmodelcontextprotocolstreamablehttpv",
    "anthropicmodelcontextprotocolv",
    "anthropicmodelcontextprotocolv1",
    "anthropicmodelcontextprotocolv2",
    "anthropicmodelcontextprotocolwebsocket",
    "anthropicmodelcontextprotocolwebsockets",
    "anthropicmodelcontextprotocolwebsocketsv",
    "anthropicmodelcontextprotocolwebsocketv",
    "googlea2a",
    "googlea2ahttp",
    "googlea2ahttpv",
    "googlea2ajsonrpc",
    "googlea2ajsonrpcv",
    "googlea2aoverhttp",
    "googlea2aoverhttpv",
    "googlea2aoverjsonrpc",
    "googlea2aoverjsonrpcv",
    "googlea2aprotocol",
    "googlea2av",
    "googleagent2agent",
    "googleagent2agenthttp",
    "googleagent2agenthttpv",
    "googleagent2agentjsonrpc",
    "googleagent2agentjsonrpcv",
    "googleagent2agentoverhttp",
    "googleagent2agentoverhttpv",
    "googleagent2agentoverstreamablehttp",
    "googleagent2agentoverstreamablehttpv",
    "googleagent2agentoverwebsocket",
    "googleagent2agentoverwebsockets",
    "googleagent2agentoverwebsocketsv",
    "googleagent2agentoverwebsocketv",
    "googleagent2agentprotocol",
    "googleagent2agentprotocolv",
    "googleagent2agentstreamablehttp",
    "googleagent2agentstreamablehttpv",
    "googleagent2agentv",
    "googleagent2agentwebsocket",
    "googleagent2agentwebsockets",
    "googleagent2agentwebsocketsv",
    "googleagent2agentwebsocketv",
    "googleagenttoagent",
    "googleagenttoagenthttp",
    "googleagenttoagenthttpv",
    "googleagenttoagentjsonrpc",
    "googleagenttoagentjsonrpcv",
    "googleagenttoagentoverhttp",
    "googleagenttoagentoverhttpv",
    "googleagenttoagentoverstreamablehttp",
    "googleagenttoagentoverstreamablehttpv",
    "googleagenttoagentoverwebsocket",
    "googleagenttoagentoverwebsockets",
    "googleagenttoagentoverwebsocketsv",
    "googleagenttoagentoverwebsocketv",
    "googleagenttoagentprotocol",
    "googleagenttoagentprotocolv",
    "googleagenttoagentstreamablehttp",
    "googleagenttoagentstreamablehttpv",
    "googleagenttoagentv",
    "googleagenttoagentwebsocket",
    "googleagenttoagentwebsockets",
    "googleagenttoagentwebsocketsv",
    "googleagenttoagentwebsocketv",
    "mcp",
    "mcphttp",
    "mcphttpv",
    "mcpjsonrpc",
    "mcpjsonrpcv",
    "mcpjsonrpcv1",
    "mcpjsonrpcv2",
    "mcpoverhttp",
    "mcpoverhttpv",
    "mcpoverjsonrpc",
    "mcpoverjsonrpcv",
    "mcpoverjsonrpcv1",
    "mcpoverjsonrpcv2",
    "mcpoversse",
    "mcpoverssev",
    "mcpoverssev1",
    "mcpoverssev2",
    "mcpoverstdio",
    "mcpoverstdiov",
    "mcpoverstdiov1",
    "mcpoverstdiov2",
    "mcpoverstreamablehttp",
    "mcpoverstreamablehttpv",
    "mcpoverstreamablehttpv1",
    "mcpoverstreamablehttpv2",
    "mcpoverwebsocket",
    "mcpoverwebsockets",
    "mcpoverwebsocketsv",
    "mcpoverwebsocketv",
    "mcpoverws",
    "mcpoverwsv",
    "mcpsse",
    "mcpssev",
    "mcpssev1",
    "mcpssev2",
    "mcpstdio",
    "mcpstdiov",
    "mcpstdiov1",
    "mcpstdiov2",
    "mcpstreamablehttp",
    "mcpstreamablehttpv",
    "mcpstreamablehttpv1",
    "mcpstreamablehttpv2",
    "mcpv",
    "mcpv1",
    "mcpv2",
    "mcpwebsocket",
    "mcpwebsockets",
    "mcpwebsocketsv",
    "mcpwebsocketv",
    "mcpws",
    "mcpwsv",
    "modelcontextprotocol",
    "modelcontextprotocolhttp",
    "modelcontextprotocolhttpv",
    "modelcontextprotocoljsonrpc",
    "modelcontextprotocoljsonrpcv",
    "modelcontextprotocoljsonrpcv1",
    "modelcontextprotocoljsonrpcv2",
    "modelcontextprotocoloverhttp",
    "modelcontextprotocoloverhttpv",
    "modelcontextprotocoloverstreamablehttp",
    "modelcontextprotocoloverstreamablehttpv",
    "modelcontextprotocoloverstreamablehttpv1",
    "modelcontextprotocoloverstreamablehttpv2",
    "modelcontextprotocoloverwebsocket",
    "modelcontextprotocoloverwebsockets",
    "modelcontextprotocoloverwebsocketsv",
    "modelcontextprotocoloverwebsocketv",
    "modelcontextprotocolsse",
    "modelcontextprotocolssev",
    "modelcontextprotocolssev1",
    "modelcontextprotocolssev2",
    "modelcontextprotocolstdio",
    "modelcontextprotocolstdiov",
    "modelcontextprotocolstdiov1",
    "modelcontextprotocolstdiov2",
    "modelcontextprotocolstreamablehttp",
    "modelcontextprotocolstreamablehttpv",
    "modelcontextprotocolstreamablehttpv1",
    "modelcontextprotocolstreamablehttpv2",
    "modelcontextprotocolv",
    "modelcontextprotocolv1",
    "modelcontextprotocolv2",
    "modelcontextprotocolwebsocket",
    "modelcontextprotocolwebsockets",
    "modelcontextprotocolwebsocketsv",
    "modelcontextprotocolwebsocketv",
    "openaimcp",
    "openaimcphttp",
    "openaimcphttpv",
    "openaimcpoverhttp",
    "openaimcpoverhttpv",
    "openaimcpoversse",
    "openaimcpoverssev",
    "openaimcpoverstreamablehttp",
    "openaimcpoverstreamablehttpv",
    "openaimcpoverwebsocket",
    "openaimcpoverwebsockets",
    "openaimcpoverwebsocketsv",
    "openaimcpoverwebsocketv",
    "openaimcpprotocol",
    "openaimcpsse",
    "openaimcpssev",
    "openaimcpstreamablehttp",
    "openaimcpstreamablehttpv",
    "openaimcpwebsocket",
    "openaimcpwebsockets",
    "openaimcpwebsocketsv",
    "openaimcpwebsocketv",
    "openaimodelcontextprotocol",
    "openaimodelcontextprotocoloversse",
    "openaimodelcontextprotocoloverssev",
    "openaimodelcontextprotocoloverstreamablehttp",
    "openaimodelcontextprotocoloverstreamablehttpv",
    "openaimodelcontextprotocoloverwebsocket",
    "openaimodelcontextprotocoloverwebsockets",
    "openaimodelcontextprotocoloverwebsocketsv",
    "openaimodelcontextprotocoloverwebsocketv",
    "openaimodelcontextprotocolsse",
    "openaimodelcontextprotocolssev",
    "openaimodelcontextprotocolstreamablehttp",
    "openaimodelcontextprotocolstreamablehttpv",
    "openaimodelcontextprotocolv",
    "openaimodelcontextprotocolv1",
    "openaimodelcontextprotocolv2",
    "openaimodelcontextprotocolwebsocket",
    "openaimodelcontextprotocolwebsockets",
    "openaimodelcontextprotocolwebsocketsv",
    "openaimodelcontextprotocolwebsocketv",
];

fn expected(field: ProvenanceField, value: Option<&str>) -> Option<String> {
    match field {
        ProvenanceField::ProviderRequestId => original::normalized_provider_request_id(value),
        ProvenanceField::AgentProtocol => original::normalized_agent_protocol(value),
        ProvenanceField::ComplianceProfile => original::normalized_compliance_profile(value),
    }
}

fn compare(field: ProvenanceField, value: Option<&str>) {
    let wanted = expected(field, value);
    let actual = project(field, value).expect("genuine HIA rejected a typed UTF-8 frame");
    assert_eq!(
        actual,
        wanted,
        "field={field:?}, raw length={:?}",
        value.map(str::len)
    );
}

fn frame(field: ProvenanceField, value: Option<&[u8]>) -> Vec<u8> {
    let mut bytes = b"WPP1".to_vec();
    bytes.extend_from_slice(&[field as u8, u8::from(value.is_some())]);
    bytes.extend_from_slice(value.unwrap_or(b""));
    bytes
}

unsafe extern "C" {
    fn trnm_worker_audit_provenance_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn raw_call(input: &[u8], capacity: usize, scratch_len: usize) -> (u32, Vec<u8>) {
    const GUARD: usize = 17;
    let mut source = vec![0x6b; GUARD];
    source.extend_from_slice(input);
    source.resize(GUARD + input.len() + GUARD, 0x6b);
    let mut output = vec![0xa5; GUARD + capacity + GUARD];
    let mut scratch = vec![0x9c; GUARD + scratch_len + GUARD];
    // SAFETY: all backing allocations are live and disjoint. Admitted ranges
    // exclude both guard regions, and the linked function is the real HIA entry.
    let returned = unsafe {
        trnm_worker_audit_provenance_hia_v1(
            source.as_ptr().add(GUARD),
            input.len(),
            output.as_mut_ptr().add(GUARD),
            capacity,
            scratch.as_mut_ptr().add(GUARD),
            scratch_len,
        )
    };
    assert_eq!(&source[GUARD..GUARD + input.len()], input);
    assert!(source[..GUARD].iter().all(|&b| b == 0x6b));
    assert!(source[GUARD + input.len()..].iter().all(|&b| b == 0x6b));
    assert!(output[..GUARD].iter().all(|&b| b == 0xa5));
    assert!(output[GUARD + capacity..].iter().all(|&b| b == 0xa5));
    assert!(scratch.iter().all(|&b| b == 0x9c));
    (returned, output[GUARD..GUARD + capacity].to_vec())
}

fn raw_expect(input: &[u8], capacity: usize, scratch_len: usize, returned: u32, prefix: &[u8]) {
    let (actual, output) = raw_call(input, capacity, scratch_len);
    assert_eq!(actual, returned);
    assert!(prefix.len() <= capacity);
    assert_eq!(&output[..prefix.len()], prefix);
    assert!(output[prefix.len()..].iter().all(|&b| b == 0xa5));
}

#[test]
fn typed_original_none_empty_and_known_canonical_values() {
    for field in FIELDS {
        for value in [
            None,
            Some(""),
            Some(" "),
            Some("Request_1-Ab.C"),
            Some("MCP"),
            Some("Google Agent-to-Agent v27"),
            Some("CN/PII.Restricted"),
        ] {
            compare(field, value);
        }
    }
}

#[test]
fn typed_provider_request_id_preserves_all_boundary_controls_and_fillers() {
    let mut codepoints: BTreeSet<u32> = WHITE.into_iter().chain(FILLER).collect();
    codepoints.extend(0..=31);
    codepoints.extend(0x7f..=0x9f);
    for cp in codepoints {
        let edge = char::from_u32(cp).unwrap();
        for value in [
            format!("{edge}Req_1-Ab.C{edge}"),
            format!("{edge}Req_1-Ab.C"),
            format!("Req_1-Ab.C{edge}"),
            format!("Req{edge}1"),
            edge.to_string(),
        ] {
            compare(ProvenanceField::ProviderRequestId, Some(&value));
        }
    }
}

#[test]
fn typed_protocol_aliases_and_future_numeric_suffixes_match_original() {
    for &alias in PROTOCOL_ALIASES {
        for value in [
            alias.to_string(),
            alias.to_ascii_uppercase(),
            format!("{alias}912345"),
            format!("\u{2003}{alias}\u{3000}"),
        ] {
            compare(ProvenanceField::AgentProtocol, Some(&value));
        }
        let decorated: String = alias.chars().flat_map(|c| [c, '.']).collect();
        compare(ProvenanceField::AgentProtocol, Some(&decorated));
    }
    for value in [
        "MCP v",
        "MCP v-27",
        "MCP v27!",
        "MCP wrong",
        "MCP\0",
        "MCP\u{feff}",
        "A2A 9z",
        "1MCP",
        "0123",
        "A2A\0HTTP",
        "mcpv1x",
        "mcpoverwebsocketsv99",
    ] {
        compare(ProvenanceField::AgentProtocol, Some(value));
    }
}

#[test]
fn typed_protocol_and_profile_distinguish_all_unicode_trim_members() {
    let extras = [
        0x1c, 0x1d, 0x1e, 0x1f, 0x7f, 0x80, 0x9f, 0x180e, 0xfeff, 0x200b, 0x2060,
    ];
    for cp in WHITE.into_iter().chain(extras) {
        let edge = char::from_u32(cp).unwrap();
        for (field, text) in [
            (ProvenanceField::AgentProtocol, "MCP"),
            (ProvenanceField::ComplianceProfile, "EU.AUDIT_1"),
        ] {
            for value in [
                format!("{edge}{text}{edge}"),
                format!("{edge}{text}"),
                format!("{text}{edge}"),
                format!("A{edge}b"),
                edge.to_string(),
            ] {
                compare(field, Some(&value));
            }
        }
    }
}

#[test]
fn typed_all_ascii_positions_and_separator_adjacency_match_original() {
    for byte in 0u8..=127 {
        let c = char::from(byte);
        for value in [format!("{c}A-b"), format!("A{c}b"), format!("A-b{c}")] {
            for field in FIELDS {
                compare(field, Some(&value));
            }
        }
    }
    for a in "-_./\\ ".chars() {
        for b in "-_./\\ ".chars() {
            for value in [format!("EU{a}{b}AUDIT"), format!("EU{a}AUDIT{b}1")] {
                compare(ProvenanceField::ComplianceProfile, Some(&value));
            }
        }
    }
}

#[test]
fn typed_post_trim_field_lengths_preserve_all_boundary_decisions() {
    for length in [0, 1, 2, 3, 63, 64, 65, 127, 128, 129, 256, 4097] {
        let request = "A".repeat(length);
        compare(ProvenanceField::ProviderRequestId, Some(&request));
        compare(
            ProvenanceField::ProviderRequestId,
            Some(&format!("\0{request}\u{feff}")),
        );
        let profile = if length >= 3 {
            format!("A-{}", "z".repeat(length - 2))
        } else {
            "A".repeat(length)
        };
        compare(ProvenanceField::ComplianceProfile, Some(&profile));
        compare(
            ProvenanceField::ComplianceProfile,
            Some(&format!("\u{2003}{profile}\u{3000}")),
        );
        let protocol = if length >= 3 {
            format!("MCP{}", ".".repeat(length - 3))
        } else {
            "M".repeat(length)
        };
        compare(ProvenanceField::AgentProtocol, Some(&protocol));
        compare(
            ProvenanceField::AgentProtocol,
            Some(&format!("\u{2003}{protocol}\u{3000}")),
        );
    }
}

#[test]
fn typed_long_raw_payloads_over_seventeen_mib_reach_native_unchanged() {
    for (field, unit, middle) in [
        (
            ProvenanceField::ProviderRequestId,
            "\u{feff}\0\u{0081}",
            "Req_1-Ab.C",
        ),
        (
            ProvenanceField::AgentProtocol,
            "\u{2003}\u{0085}\u{3000}",
            "MCP over WS v27",
        ),
        (
            ProvenanceField::ComplianceProfile,
            "\u{2003}\u{0085}\u{3000}",
            "CN/PII.Restricted",
        ),
    ] {
        let edge = unit.repeat(((17 << 20) / unit.len()) + 1);
        let raw = format!("{edge}{middle}{edge}");
        assert!(raw.len() > 17 << 20);
        compare(field, Some(&raw));
        compare(field, Some(&edge));
    }
    let untrimmed = format!("{}MCP", "!".repeat((17 << 20) + 1));
    compare(ProvenanceField::AgentProtocol, Some(&untrimmed));
}

#[test]
fn typed_frames_over_sixty_four_mib_are_not_a_journal_fixture_cap() {
    let raw = format!("{}Req_1-Ab.C", "\0".repeat((64 << 20) + 1));
    assert!(raw.len() > 64 << 20);
    compare(ProvenanceField::ProviderRequestId, Some(&raw));
}

#[test]
fn raw_malformed_framing_and_utf8_refuse_before_capacity_atomically() {
    let good = frame(ProvenanceField::AgentProtocol, Some(b"MCP"));
    let mut cases: Vec<Vec<u8>> = (0..6).map(|length| good[..length].to_vec()).collect();
    for (offset, value) in [
        (0, b'X'),
        (1, b'X'),
        (2, b'X'),
        (3, b'X'),
        (4, 3),
        (4, 255),
        (5, 2),
        (5, 255),
    ] {
        let mut bad = good.clone();
        bad[offset] = value;
        cases.push(bad);
    }
    for field in FIELDS {
        let mut absent_payload = frame(field, None);
        absent_payload.push(b'x');
        cases.push(absent_payload);
        for invalid in [
            b"\x80".as_slice(),
            b"\xc0\x80",
            b"\xc1\xbf",
            b"\xe0\x80\x80",
            b"\xed\xa0\x80",
            b"\xf0\x80\x80\x80",
            b"\xf4\x90\x80\x80",
            b"\xf5\x80\x80\x80",
            b"\xff",
            b"A\xe2\x80",
            b"\xe2(\xa1",
        ] {
            cases.push(frame(field, Some(invalid)));
        }
    }
    for input in cases {
        for capacity in [0, 1, 129, 145] {
            raw_expect(&input, capacity, 17, 0xffff_ffff, b"");
        }
    }
}

#[test]
fn raw_all_short_output_capacities_refuse_without_mutation() {
    let request = "A".repeat(128);
    let profile = format!("A-{}", "z".repeat(62));
    for (field, value) in [
        (ProvenanceField::ProviderRequestId, request.as_str()),
        (ProvenanceField::AgentProtocol, "MCP"),
        (ProvenanceField::ComplianceProfile, profile.as_str()),
    ] {
        let canonical = expected(field, Some(value)).unwrap();
        let mut wanted = vec![1];
        wanted.extend_from_slice(canonical.as_bytes());
        let input = frame(field, Some(value.as_bytes()));
        for capacity in 0..wanted.len() {
            raw_expect(&input, capacity, 0, 0xffff_fffe, b"");
        }
        raw_expect(&input, wanted.len(), 1, wanted.len() as u32, &wanted);
    }
    for field in FIELDS {
        for value in [None, Some(b"".as_slice()), Some(b"!")] {
            let input = frame(field, value);
            raw_expect(&input, 0, 0, 0xffff_fffe, b"");
            raw_expect(&input, 1, 17, 1, b"\0");
        }
    }
}

#[test]
fn raw_success_presence_payload_and_unused_buffers_remain_exact() {
    for field in FIELDS {
        for value in [
            None,
            Some(""),
            Some("\u{2003}Req_1-Ab.C\u{3000}"),
            Some("\0Req_1-Ab.C\u{feff}"),
            Some("MCP over WS v27"),
            Some("Google Agent-to-Agent Protocol v999"),
            Some("CN\\PII.Restricted"),
            Some("CN  PII"),
            Some("\u{200b}MCP"),
            Some("鏈🧾"),
        ] {
            let canonical = expected(field, value);
            let mut wanted = vec![u8::from(canonical.is_some())];
            if let Some(text) = canonical {
                wanted.extend_from_slice(text.as_bytes());
            }
            let input = frame(field, value.map(str::as_bytes));
            for scratch_len in [0, 1, 17, 128] {
                raw_expect(&input, 145, scratch_len, wanted.len() as u32, &wanted);
            }
        }
    }
}

#[test]
fn raw_late_invalid_utf8_after_wide_prefix_precedes_semantic_none() {
    let mut invalid = vec![b' '; (1 << 20) + 129];
    invalid.extend_from_slice(b"MCP\xff");
    for field in FIELDS {
        let input = frame(field, Some(&invalid));
        for capacity in [0, 1, 129] {
            raw_expect(&input, capacity, 17, 0xffff_ffff, b"");
        }
    }
}

#[rustfmt::skip]
mod original {
fn is_invisible_filler(c: char) -> bool {
    matches!(
        c,
        '\u{FEFF}' // ZERO WIDTH NO-BREAK SPACE / BOM
            | '\u{200B}' // ZERO WIDTH SPACE
            | '\u{200C}' // ZERO WIDTH NON-JOINER
            | '\u{200D}' // ZERO WIDTH JOINER
            | '\u{200E}' // LEFT-TO-RIGHT MARK
            | '\u{200F}' // RIGHT-TO-LEFT MARK
            | '\u{061C}' // ARABIC LETTER MARK (bidi/invisible)
            | '\u{2060}' // WORD JOINER
            | '\u{2061}' // FUNCTION APPLICATION (invisible operator)
            | '\u{2062}' // INVISIBLE TIMES
            | '\u{2063}' // INVISIBLE SEPARATOR
            | '\u{2064}' // INVISIBLE PLUS
            | '\u{2066}' // LEFT-TO-RIGHT ISOLATE
            | '\u{2067}' // RIGHT-TO-LEFT ISOLATE
            | '\u{2068}' // FIRST STRONG ISOLATE
            | '\u{2069}' // POP DIRECTIONAL ISOLATE
            | '\u{00AD}' // SOFT HYPHEN
            | '\u{034F}' // COMBINING GRAPHEME JOINER (non-rendering)
            | '\u{180E}' // MONGOLIAN VOWEL SEPARATOR (historically zero-width)
            | '\u{FE0E}' // VARIATION SELECTOR-15 (text presentation)
            | '\u{FE0F}' // VARIATION SELECTOR-16 (emoji presentation)
    )
}

pub(crate) fn normalized_optional_field(value: Option<&str>) -> Option<String> {
    value
        .map(str::trim)
        .filter(|v| !v.is_empty())
        .map(ToOwned::to_owned)
}

pub(crate) fn trim_boundary_audit_fillers(value: &str) -> &str {
    value.trim_matches(|c: char| c.is_whitespace() || c.is_control() || is_invisible_filler(c))
}

pub(crate) fn normalized_provider_request_id(value: Option<&str>) -> Option<String> {
    let normalized =
        trim_boundary_audit_fillers(normalized_optional_field(value)?.as_str()).to_string();
    if normalized.is_empty() {
        return None;
    }
    let is_allowed = normalized
        .chars()
        .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.'));
    let starts_and_ends_alnum = normalized
        .chars()
        .next()
        .zip(normalized.chars().last())
        .map(|(start, end)| start.is_ascii_alphanumeric() && end.is_ascii_alphanumeric())
        .unwrap_or(false);
    if is_allowed && starts_and_ends_alnum && normalized.len() <= 128 {
        Some(normalized)
    } else {
        None
    }
}

pub(crate) fn normalized_agent_protocol(value: Option<&str>) -> Option<String> {
    let normalized = normalized_optional_field(value)?.to_ascii_lowercase();
    let has_disallowed_chars = normalized
        .chars()
        .any(|c| c.is_control() || is_invisible_filler(c) || !c.is_ascii());
    if has_disallowed_chars || normalized.len() > 128 {
        return None;
    }

    let alias_key: String = normalized
        .chars()
        .filter(|c| c.is_ascii_alphanumeric())
        .collect();
    let alias_key = alias_key.trim_end_matches(|c: char| c.is_ascii_digit());
    match alias_key {
        "mcp"
        | "mcpv"
        | "mcpv1"
        | "mcpv2"
        | "mcpjsonrpc"
        | "mcpjsonrpcv"
        | "mcpjsonrpcv1"
        | "mcpjsonrpcv2"
        | "mcpoverjsonrpc"
        | "mcpoverjsonrpcv"
        | "mcpoverjsonrpcv1"
        | "mcpoverjsonrpcv2"
        | "mcpstdio"
        | "mcpstdiov"
        | "mcpstdiov1"
        | "mcpstdiov2"
        | "mcpoverstdio"
        | "mcpoverstdiov"
        | "mcpoverstdiov1"
        | "mcpoverstdiov2"
        | "mcpsse"
        | "mcpssev"
        | "mcpssev1"
        | "mcpssev2"
        | "mcpoversse"
        | "mcpoverssev"
        | "mcpoverssev1"
        | "mcpoverssev2"
        | "modelcontextprotocol"
        | "modelcontextprotocolv"
        | "modelcontextprotocolv1"
        | "modelcontextprotocolv2"
        | "modelcontextprotocoljsonrpc"
        | "modelcontextprotocoljsonrpcv"
        | "modelcontextprotocoljsonrpcv1"
        | "modelcontextprotocoljsonrpcv2"
        | "modelcontextprotocolstdio"
        | "modelcontextprotocolstdiov"
        | "modelcontextprotocolstdiov1"
        | "modelcontextprotocolstdiov2"
        | "modelcontextprotocolsse"
        | "modelcontextprotocolssev"
        | "modelcontextprotocolssev1"
        | "modelcontextprotocolssev2"
        | "mcpstreamablehttp"
        | "mcpstreamablehttpv"
        | "mcpstreamablehttpv1"
        | "mcpstreamablehttpv2"
        | "mcpoverstreamablehttp"
        | "mcpoverstreamablehttpv"
        | "mcpoverstreamablehttpv1"
        | "mcpoverstreamablehttpv2"
        | "modelcontextprotocolstreamablehttp"
        | "modelcontextprotocolstreamablehttpv"
        | "modelcontextprotocolstreamablehttpv1"
        | "modelcontextprotocolstreamablehttpv2"
        | "modelcontextprotocoloverstreamablehttp"
        | "modelcontextprotocoloverstreamablehttpv"
        | "modelcontextprotocoloverstreamablehttpv1"
        | "modelcontextprotocoloverstreamablehttpv2"
        | "mcphttp"
        | "mcphttpv"
        | "mcpoverhttp"
        | "mcpoverhttpv"
        | "modelcontextprotocolhttp"
        | "modelcontextprotocolhttpv"
        | "modelcontextprotocoloverhttp"
        | "modelcontextprotocoloverhttpv"
        | "openaimcp"
        | "openaimcpprotocol"
        | "openaimodelcontextprotocol"
        | "openaimodelcontextprotocolv"
        | "openaimodelcontextprotocolv1"
        | "openaimodelcontextprotocolv2"
        | "openaimcphttp"
        | "openaimcphttpv"
        | "openaimcpoverhttp"
        | "openaimcpoverhttpv"
        | "openaimcpstreamablehttp"
        | "openaimcpstreamablehttpv"
        | "openaimcpoverstreamablehttp"
        | "openaimcpoverstreamablehttpv"
        | "openaimcpsse"
        | "openaimcpssev"
        | "openaimcpoversse"
        | "openaimcpoverssev"
        | "openaimodelcontextprotocolstreamablehttp"
        | "openaimodelcontextprotocolstreamablehttpv"
        | "openaimodelcontextprotocoloverstreamablehttp"
        | "openaimodelcontextprotocoloverstreamablehttpv"
        | "openaimodelcontextprotocolsse"
        | "openaimodelcontextprotocolssev"
        | "openaimodelcontextprotocoloversse"
        | "openaimodelcontextprotocoloverssev"
        | "mcpwebsocket"
        | "mcpwebsocketv"
        | "mcpwebsockets"
        | "mcpwebsocketsv"
        | "mcpws"
        | "mcpwsv"
        | "mcpoverwebsocket"
        | "mcpoverwebsocketv"
        | "mcpoverwebsockets"
        | "mcpoverwebsocketsv"
        | "mcpoverws"
        | "mcpoverwsv"
        | "modelcontextprotocolwebsocket"
        | "modelcontextprotocolwebsocketv"
        | "modelcontextprotocolwebsockets"
        | "modelcontextprotocolwebsocketsv"
        | "modelcontextprotocoloverwebsocket"
        | "modelcontextprotocoloverwebsocketv"
        | "modelcontextprotocoloverwebsockets"
        | "modelcontextprotocoloverwebsocketsv"
        | "openaimcpwebsocket"
        | "openaimcpwebsocketv"
        | "openaimcpwebsockets"
        | "openaimcpwebsocketsv"
        | "openaimcpoverwebsocket"
        | "openaimcpoverwebsocketv"
        | "openaimcpoverwebsockets"
        | "openaimcpoverwebsocketsv"
        | "openaimodelcontextprotocolwebsocket"
        | "openaimodelcontextprotocolwebsocketv"
        | "openaimodelcontextprotocolwebsockets"
        | "openaimodelcontextprotocolwebsocketsv"
        | "openaimodelcontextprotocoloverwebsocket"
        | "openaimodelcontextprotocoloverwebsocketv"
        | "openaimodelcontextprotocoloverwebsockets"
        | "openaimodelcontextprotocoloverwebsocketsv"
        | "anthropicmcp"
        | "anthropicmcpprotocol"
        | "anthropicmodelcontextprotocol"
        | "anthropicmodelcontextprotocolv"
        | "anthropicmodelcontextprotocolv1"
        | "anthropicmodelcontextprotocolv2"
        | "anthropicmcphttp"
        | "anthropicmcphttpv"
        | "anthropicmcpoverhttp"
        | "anthropicmcpoverhttpv"
        | "anthropicmcpstreamablehttp"
        | "anthropicmcpstreamablehttpv"
        | "anthropicmcpoverstreamablehttp"
        | "anthropicmcpoverstreamablehttpv"
        | "anthropicmcpsse"
        | "anthropicmcpssev"
        | "anthropicmcpoversse"
        | "anthropicmcpoverssev"
        | "anthropicmodelcontextprotocolhttp"
        | "anthropicmodelcontextprotocolhttpv"
        | "anthropicmodelcontextprotocoloverhttp"
        | "anthropicmodelcontextprotocoloverhttpv"
        | "anthropicmodelcontextprotocolstreamablehttp"
        | "anthropicmodelcontextprotocolstreamablehttpv"
        | "anthropicmodelcontextprotocoloverstreamablehttp"
        | "anthropicmodelcontextprotocoloverstreamablehttpv"
        | "anthropicmodelcontextprotocolsse"
        | "anthropicmodelcontextprotocolssev"
        | "anthropicmodelcontextprotocoloversse"
        | "anthropicmodelcontextprotocoloverssev"
        | "anthropicmcpwebsocket"
        | "anthropicmcpwebsocketv"
        | "anthropicmcpwebsockets"
        | "anthropicmcpwebsocketsv"
        | "anthropicmcpoverwebsocket"
        | "anthropicmcpoverwebsocketv"
        | "anthropicmcpoverwebsockets"
        | "anthropicmcpoverwebsocketsv"
        | "anthropicmodelcontextprotocolwebsocket"
        | "anthropicmodelcontextprotocolwebsocketv"
        | "anthropicmodelcontextprotocolwebsockets"
        | "anthropicmodelcontextprotocolwebsocketsv"
        | "anthropicmodelcontextprotocoloverwebsocket"
        | "anthropicmodelcontextprotocoloverwebsocketv"
        | "anthropicmodelcontextprotocoloverwebsockets"
        | "anthropicmodelcontextprotocoloverwebsocketsv" => Some("mcp".to_string()),
        "a2a"
        | "a2av"
        | "a2av1"
        | "a2av2"
        | "a2ajsonrpc"
        | "a2ajsonrpcv"
        | "a2ajsonrpcv1"
        | "a2ajsonrpcv2"
        | "a2aoverjsonrpc"
        | "a2aoverjsonrpcv"
        | "a2aoverjsonrpcv1"
        | "a2aoverjsonrpcv2"
        | "a2astdio"
        | "a2astdiov"
        | "a2astdiov1"
        | "a2astdiov2"
        | "a2aoverstdio"
        | "a2aoverstdiov"
        | "a2aoverstdiov1"
        | "a2aoverstdiov2"
        | "a2asse"
        | "a2assev"
        | "a2assev1"
        | "a2assev2"
        | "a2aoversse"
        | "a2aoverssev"
        | "a2aoverssev1"
        | "a2aoverssev2"
        | "a2aprotocol"
        | "agent2agent"
        | "agenttoagent"
        | "agent2agentprotocol"
        | "agenttoagentprotocol"
        | "agent2agentprotocolv"
        | "agent2agentprotocolv1"
        | "agent2agentprotocolv2"
        | "agenttoagentprotocolv"
        | "agenttoagentprotocolv1"
        | "agenttoagentprotocolv2"
        | "agent2agentv"
        | "agent2agentv1"
        | "agent2agentv2"
        | "agenttoagentv"
        | "agenttoagentv1"
        | "agenttoagentv2"
        | "agent2agentjsonrpc"
        | "agent2agentjsonrpcv"
        | "agent2agentjsonrpcv1"
        | "agent2agentjsonrpcv2"
        | "agent2agentstdio"
        | "agent2agentstdiov"
        | "agent2agentstdiov1"
        | "agent2agentstdiov2"
        | "agenttoagentjsonrpc"
        | "agenttoagentjsonrpcv"
        | "agenttoagentjsonrpcv1"
        | "agenttoagentjsonrpcv2"
        | "agenttoagentstdio"
        | "agenttoagentstdiov"
        | "agenttoagentstdiov1"
        | "agenttoagentstdiov2"
        | "agent2agentprotocoljsonrpc"
        | "agent2agentprotocoljsonrpcv"
        | "agent2agentprotocoljsonrpcv1"
        | "agent2agentprotocoljsonrpcv2"
        | "agent2agentprotocolstdio"
        | "agent2agentprotocolstdiov"
        | "agent2agentprotocolstdiov1"
        | "agent2agentprotocolstdiov2"
        | "agenttoagentprotocoljsonrpc"
        | "agenttoagentprotocoljsonrpcv"
        | "agenttoagentprotocoljsonrpcv1"
        | "agenttoagentprotocoljsonrpcv2"
        | "agenttoagentprotocolstdio"
        | "agenttoagentprotocolstdiov"
        | "agenttoagentprotocolstdiov1"
        | "agenttoagentprotocolstdiov2"
        | "a2astreamablehttp"
        | "a2astreamablehttpv"
        | "a2astreamablehttpv1"
        | "a2astreamablehttpv2"
        | "a2aoverstreamablehttp"
        | "a2aoverstreamablehttpv"
        | "a2aoverstreamablehttpv1"
        | "a2aoverstreamablehttpv2"
        | "a2ahttp"
        | "a2ahttpv"
        | "a2aoverhttp"
        | "a2aoverhttpv"
        | "a2awebsocket"
        | "a2awebsocketv"
        | "a2awebsockets"
        | "a2awebsocketsv"
        | "a2aws"
        | "a2awsv"
        | "a2aoverwebsocket"
        | "a2aoverwebsocketv"
        | "a2aoverwebsockets"
        | "a2aoverwebsocketsv"
        | "a2aoverws"
        | "a2aoverwsv"
        | "agent2agenthttp"
        | "agent2agenthttpv"
        | "agenttoagenthttp"
        | "agenttoagenthttpv"
        | "agent2agentprotocolhttp"
        | "agent2agentprotocolhttpv"
        | "agenttoagentprotocolhttp"
        | "agenttoagentprotocolhttpv"
        | "agent2agentwebsocket"
        | "agent2agentwebsocketv"
        | "agent2agentwebsockets"
        | "agent2agentwebsocketsv"
        | "agent2agentoverwebsocket"
        | "agent2agentoverwebsocketv"
        | "agent2agentoverwebsockets"
        | "agent2agentoverwebsocketsv"
        | "agenttoagentwebsocket"
        | "agenttoagentwebsocketv"
        | "agenttoagentwebsockets"
        | "agenttoagentwebsocketsv"
        | "agenttoagentoverwebsocket"
        | "agenttoagentoverwebsocketv"
        | "agenttoagentoverwebsockets"
        | "agenttoagentoverwebsocketsv"
        | "agent2agentprotocolwebsocket"
        | "agent2agentprotocolwebsocketv"
        | "agent2agentprotocolwebsockets"
        | "agent2agentprotocolwebsocketsv"
        | "agent2agentprotocoloverwebsocket"
        | "agent2agentprotocoloverwebsocketv"
        | "agent2agentprotocoloverwebsockets"
        | "agent2agentprotocoloverwebsocketsv"
        | "agenttoagentprotocolwebsocket"
        | "agenttoagentprotocolwebsocketv"
        | "agenttoagentprotocolwebsockets"
        | "agenttoagentprotocolwebsocketsv"
        | "agenttoagentprotocoloverwebsocket"
        | "agenttoagentprotocoloverwebsocketv"
        | "agenttoagentprotocoloverwebsockets"
        | "agenttoagentprotocoloverwebsocketsv"
        | "agent2agentstreamablehttp"
        | "agent2agentstreamablehttpv"
        | "agent2agentstreamablehttpv1"
        | "agent2agentstreamablehttpv2"
        | "agenttoagentstreamablehttp"
        | "agenttoagentstreamablehttpv"
        | "agenttoagentstreamablehttpv1"
        | "agenttoagentstreamablehttpv2"
        | "googlea2a"
        | "googlea2av"
        | "googlea2ajsonrpc"
        | "googlea2ajsonrpcv"
        | "googlea2aoverjsonrpc"
        | "googlea2aoverjsonrpcv"
        | "googlea2aprotocol"
        | "googlea2ahttp"
        | "googlea2ahttpv"
        | "googlea2aoverhttp"
        | "googlea2aoverhttpv"
        | "googleagent2agent"
        | "googleagent2agentprotocol"
        | "googleagent2agentv"
        | "googleagent2agentprotocolv"
        | "googleagent2agentjsonrpc"
        | "googleagent2agentjsonrpcv"
        | "googleagent2agentstreamablehttp"
        | "googleagent2agentstreamablehttpv"
        | "googleagent2agentoverstreamablehttp"
        | "googleagent2agentoverstreamablehttpv"
        | "googleagenttoagent"
        | "googleagenttoagentprotocol"
        | "googleagenttoagentv"
        | "googleagenttoagentprotocolv"
        | "googleagenttoagentjsonrpc"
        | "googleagenttoagentjsonrpcv"
        | "googleagenttoagentstreamablehttp"
        | "googleagenttoagentstreamablehttpv"
        | "googleagenttoagentoverstreamablehttp"
        | "googleagenttoagentoverstreamablehttpv"
        | "googleagent2agenthttp"
        | "googleagent2agenthttpv"
        | "googleagent2agentoverhttp"
        | "googleagent2agentoverhttpv"
        | "googleagent2agentwebsocket"
        | "googleagent2agentwebsocketv"
        | "googleagent2agentwebsockets"
        | "googleagent2agentwebsocketsv"
        | "googleagent2agentoverwebsocket"
        | "googleagent2agentoverwebsocketv"
        | "googleagent2agentoverwebsockets"
        | "googleagent2agentoverwebsocketsv"
        | "googleagenttoagenthttp"
        | "googleagenttoagenthttpv"
        | "googleagenttoagentoverhttp"
        | "googleagenttoagentoverhttpv"
        | "googleagenttoagentwebsocket"
        | "googleagenttoagentwebsocketv"
        | "googleagenttoagentwebsockets"
        | "googleagenttoagentwebsocketsv"
        | "googleagenttoagentoverwebsocket"
        | "googleagenttoagentoverwebsocketv"
        | "googleagenttoagentoverwebsockets"
        | "googleagenttoagentoverwebsocketsv" => Some("a2a".to_string()),
        _ => None,
    }
}

pub(crate) fn normalized_compliance_profile(value: Option<&str>) -> Option<String> {
    let raw = normalized_optional_field(value)?.to_ascii_lowercase();
    let has_disallowed_chars = raw
        .chars()
        .any(|c| c.is_control() || is_invisible_filler(c) || !c.is_ascii());
    if has_disallowed_chars {
        return None;
    }

    let normalized: String = raw
        .chars()
        .map(|c| if c.is_ascii_whitespace() { '-' } else { c })
        .collect();
    let is_allowed = normalized.chars().all(|c| {
        c.is_ascii_lowercase() || c.is_ascii_digit() || matches!(c, '-' | '_' | '.' | '/' | '\\')
    });
    let starts_with_alpha_and_ends_alnum = normalized
        .chars()
        .next()
        .zip(normalized.chars().last())
        .map(|(start, end)| start.is_ascii_lowercase() && end.is_ascii_alphanumeric())
        .unwrap_or(false);
    let has_adjacent_separators = normalized
        .chars()
        .fold((false, false), |(found, prev_sep), c| {
            let is_sep = matches!(c, '-' | '_' | '.' | '/' | '\\');
            (found || (prev_sep && is_sep), is_sep)
        })
        .0;
    let has_alpha = normalized.chars().any(|c| c.is_ascii_lowercase());
    let has_separator = normalized
        .chars()
        .any(|c| matches!(c, '-' | '_' | '.' | '/' | '\\'));
    if is_allowed
        && starts_with_alpha_and_ends_alnum
        && !has_adjacent_separators
        && normalized.len() <= 64
        && has_alpha
        && has_separator
    {
        Some(
            normalized
                .chars()
                .map(|c| {
                    if matches!(c, '_' | '.' | '/' | '\\') {
                        '-'
                    } else {
                        c
                    }
                })
                .collect(),
        )
    } else {
        None
    }
}
}
