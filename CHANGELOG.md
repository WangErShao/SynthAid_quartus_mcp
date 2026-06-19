# Changelog

## 0.1.0 (2026-06-18)

- Initial release
- Subprocess-based session via quartus_sh -s with catch + UUID sentinel protocol
- 22 tools: sessions, Tcl execution, flow stages, diagnostics, structured reports, introspection, offline parsers
- Hex-encoded Tcl command wrapping for injection prevention
- Double-layer encoding fallback for Windows Chinese systems (UTF-8 -> mbcs)
- Offline parsers: .qpf, .qsf, .sdc, timing reports, warnings, utilization
