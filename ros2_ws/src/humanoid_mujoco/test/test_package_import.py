"""Verify that the humanoid_mujoco Python package is importable."""


def test_package_import() -> None:
    """Import the installed humanoid_mujoco package."""
    import humanoid_mujoco

    assert humanoid_mujoco is not None
