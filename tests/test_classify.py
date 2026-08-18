from asm.extraction.classify import classify_operation, classify_substrate


def test_read_verbs():
    for name in ["search_flights", "get_weather", "list_files", "read_file"]:
        assert classify_operation(name).operation == "R_t"


def test_write_verbs():
    for name in ["book_flight", "save_itinerary", "update_account", "delete_record"]:
        assert classify_operation(name).operation == "W_t"


def test_transform_verbs():
    assert classify_operation("execute_shell").operation == "L_t"


def test_communicate_verbs():
    assert classify_operation("send_email").operation == "C_t"


def test_unknown_verb_returns_none():
    c = classify_operation("frobnicate_widget")
    assert c.operation is None
    assert c.confidence == "none"


def test_explicit_rule_wins():
    c = classify_operation("frobnicate_widget", rules={"frobnicate_widget": "L_t"})
    assert c.operation == "L_t"
    assert c.confidence == "high"


def test_substrate_hints():
    assert classify_substrate("flight_api")[0] == "E_x"
    assert classify_substrate("itinerary_db")[0] == "D_b"
    assert classify_substrate("local_fs")[0] == "F_s"
    assert classify_substrate("sandbox_client")[0] == "C_e"
    assert classify_substrate()[0] == "E_x"  # default
