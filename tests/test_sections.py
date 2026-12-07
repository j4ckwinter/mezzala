import fmsave

from mezzala.save.sections import optional_section


def unsupported() -> list[int]:
    raise fmsave.UnsupportedGameError("no transfer section this build can read")


def test_a_section_this_build_cannot_read_comes_back_empty_instead_of_failing_the_save():
    assert optional_section(unsupported) == []
