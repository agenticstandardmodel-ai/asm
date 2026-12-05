from asm.elements import ELEMENTS, get, Group, Period


def test_table_one_inventory():
    # Table 1, grouped by dependency period in the published inventory.
    expected = {
        "P1 Substrate-realized": {"C_e", "F_s", "D_b", "E_x"},
        "P2 Infrastructure-dependent": {"R_t", "W_t", "L_t", "C_t", "E_s"},
        "P3 Execution-dependent": {"W_s", "C_p", "S_s", "W_m", "E_m", "G_c", "E_c"},
        "P4 Cognition-dependent": {"P_c", "S_m", "P_m", "A_s"},
    }
    assert {
        period.value: {symbol for symbol, item in ELEMENTS.items() if item.period == period}
        for period in Period
    } == expected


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
