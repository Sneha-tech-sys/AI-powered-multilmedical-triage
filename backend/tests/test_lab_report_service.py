from app.services.lab_report_service import analyze_lab_report, build_trends, parse_lab_text


def test_parses_indian_formats_and_reference_ranges():
    values = {v.key: v for v in parse_lab_text(
        "Platelet Count 1,50,000 /cumm 1,50,000-4,10,000\nTLC 7.8 x10^3/uL 4.0-11.0\nVitamin D3, 25-OH 18.2 ng/mL 30-100"
    )}
    assert values["platelets"].value == 150000 and values["platelets"].status == "normal"
    assert values["wbc"].value == 7800
    assert values["vitamin_d"].value == 18.2 and values["vitamin_d"].status == "low"


def test_flags_llm_values_missing_from_source():
    a = analyze_lab_report("Hemoglobin 10.2 g/dL 12-15", [{"name": "Hb", "value": "10.2"}, {"name": "LDL", "value": "145"}])
    assert a.unverified == [{"name": "LDL", "value": "145"}]
    assert a.grounding_rate == 0.5


def test_critical_value_sets_high_urgency():
    a = analyze_lab_report("Potassium 6.9 mEq/L 3.5-5.1", [])
    assert a.critical and a.urgency == "high"
    assert a.recommended_specialists == ["General Physician"]


def test_image_upload_uses_llm_values_marked_unverified():
    a = analyze_lab_report("", [{"name": "HbA1c", "value": "8.1 %"}])
    assert a.values[0].key == "hba1c" and a.values[0].verified is False and a.values[0].status == "high"


def test_trends_group_by_test_and_compute_change():
    rec = lambda v: {"lab_analysis": {"values": [{"key": "hba1c", "value": v, "status": "high"}]}}
    trends = build_trends([("2026-10-01", rec(8.4)), ("2026-12-01", rec(7.6))])
    assert trends["hba1c"]["change"] == -0.8 and len(trends["hba1c"]["points"]) == 2
