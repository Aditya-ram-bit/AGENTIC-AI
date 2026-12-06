import sys
from pathlib import Path

import pytest

LAB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB_DIR))  # so "import service_wrapper", "import plugins" work

from plugins import PLUGINS  # noqa: E402
from service_wrapper import EDAServiceWrapper  # noqa: E402

TEST_INPUTS = LAB_DIR / "data" / "test_inputs"


@pytest.fixture(scope="session")
def p():
    """The plugin objects, for calling functions directly (without the kernel)."""
    return {name: cls() for name, cls in PLUGINS.items()}


@pytest.fixture()
def wrapper(tmp_path):
    """A service wrapper that writes its outputs to a temporary folder."""
    return EDAServiceWrapper(output_root=tmp_path)
