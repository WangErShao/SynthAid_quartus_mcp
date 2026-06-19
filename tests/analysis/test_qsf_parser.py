"""Test QSF parser."""
from synthaid_quartus_mcp.analysis.qsf_parser import parse_qsf


def test_parse_qsf(sample_qsf_path):
    settings = parse_qsf(sample_qsf_path)
    assert settings.get_first("TOP_LEVEL_ENTITY") == "my_top"
    assert settings.get_first("DEVICE") == "EP4CE22F17C6"
    assert "top.v" in settings.source_files
