from pathlib import Path


def test_bcrypt_is_constrained_to_passlib_compatible_major_version():
    requirements = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8")

    assert "bcrypt>=4.0,<5" in requirements
