from asm.elements import ELEMENTS, get, Group, Period


def test_twenty_elements():
    assert len(ELEMENTS) == 20


def test_lookup():
    assert get("E_s").name == "Execution State"
    assert get("G_c").group == Group.COGNITION
    assert get("C_e").period == Period.P1


def test_unknown_symbol_raises():
    import pytest

    with pytest.raises(KeyError):
        get("Z_z")


def test_groups_present():
    groups = {e.group for e in ELEMENTS.values()}
    assert groups == set(Group)
