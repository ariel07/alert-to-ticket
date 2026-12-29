"""Temporary proof that a failing test blocks a merge."""

import pytest


def test_fails_on_purpose() -> None:
    """Fail so that the pull request cannot be merged."""
    pytest.fail("This failure is on purpose.")
