"""Test configuration for synthaid-quartus-mcp."""
import pytest


@pytest.fixture
def sample_qpf_path(tmp_path):
    """Create a minimal .qpf file for testing."""
    p = tmp_path / "test.qpf"
    p.write_text("PROJECT_REVISION = test_proj\nPROJECT_VERSION = 21.1\n")
    return str(p)


@pytest.fixture
def sample_qsf_path(tmp_path):
    """Create a minimal .qsf file for testing."""
    p = tmp_path / "test.qsf"
    p.write_text(
        'set_global_assignment -name TOP_LEVEL_ENTITY my_top\n'
        'set_global_assignment -name DEVICE EP4CE22F17C6\n'
        'set_global_assignment -name FAMILY "Cyclone IV E"\n'
        'set_global_assignment -name VERILOG_FILE top.v\n'
    )
    return str(p)


@pytest.fixture
def sample_sdc_path(tmp_path):
    """Create a minimal .sdc file for testing."""
    p = tmp_path / "test.sdc"
    p.write_text(
        "create_clock -period 10.0 -name clk [get_ports clk]\n"
        "set_input_delay -clock clk 2.0 [all_inputs]\n"
        "set_output_delay -clock clk 2.5 [all_outputs]\n"
    )
    return str(p)
