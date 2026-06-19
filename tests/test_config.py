"""Test config module."""
from synthaid_quartus_mcp.config import normalize_path


def test_normalize_path():
    assert normalize_path("C:\\Xilinx\\test") == "C:/Xilinx/test"
    assert normalize_path("D:/already/good") == "D:/already/good"
