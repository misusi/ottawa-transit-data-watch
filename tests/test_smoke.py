"""Smoke tests.

These exist from the very first commit so that CI is meaningful from day one:
a repository that has never run its own tests is a repository nobody can trust.
"""

from __future__ import annotations


def test_package_imports() -> None:
    """The package installs and imports cleanly."""
    import ottawa_transit_data_watch

    assert ottawa_transit_data_watch is not None


def test_package_is_editable_install() -> None:
    """The package resolves to the source tree, not a stale copy in site-packages."""
    from pathlib import Path

    import ottawa_transit_data_watch

    module_path = Path(ottawa_transit_data_watch.__file__).resolve()
    assert "src" in module_path.parts, module_path
