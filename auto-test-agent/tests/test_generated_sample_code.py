from __future__ import annotations

import pytest
import sample_code as target


def test_module_imports_successfully():
    assert target is not None
