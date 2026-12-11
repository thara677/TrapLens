from evaluate import DEFAULT_CSV, evaluate


def test_examples_file_is_well_formed_and_has_no_false_alarms():
    scams, genuine, caught, _high, _miss, false_alarms, bad = evaluate(DEFAULT_CSV)
    assert bad == [] and scams > 0 and genuine > 0
    assert false_alarms == []          # genuine messages must never be flagged
    assert caught / scams >= 0.85      # guard against rules getting worse
