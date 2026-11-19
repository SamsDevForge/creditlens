from decimal import Decimal
import pytest
from creditlens.backend.engine import StatementError, analyze, compare_reports, parse_statement, repayment


def report(text, currency="INR", order="DMY"):
    return analyze(parse_statement(text.encode(), order, currency), "Test Co", currency, "test.csv")


def test_signed_debits_and_positive_typed_debits_produce_identical_totals():
    signed = report("date,amount,type\n2026-01-01,1000,credit\n2026-01-02,-250,debit\n")
    positive = report("date,amount,type\n2026-01-01,1000,credit\n2026-01-02,250,debit\n")
    assert signed["metrics"] == positive["metrics"]
    assert signed["metrics"]["net"] == 750
    assert positive["quality"]["sign_normalizations"] == 1


def test_split_debit_credit_and_decimal_totals():
    data = report("date,debit,credit\n2026-01-01,,0.30\n2026-01-02,0.10,\n2026-01-03,0.10,\n")
    assert data["metrics"]["net"] == .10
    assert data["metrics"]["outflow"] == .20


def test_explicit_date_order_never_uses_locale_inference():
    text = "date,amount\n01/02/2026,100\n"
    assert parse_statement(text.encode(), "DMY")["transactions"][0]["date"] == "2026-02-01"
    assert parse_statement(text.encode(), "MDY")["transactions"][0]["date"] == "2026-01-02"


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "abc", "1.001", "1000000000001", "0"])
def test_bad_amounts_are_rejected_without_becoming_zero(value):
    with pytest.raises(StatementError) as err:
        report(f"date,amount\n2026-01-01,{value}\n")
    assert err.value.issues[0]["row"] == 2


@pytest.mark.parametrize("text", [
    "date,amount\n2026-02-30,10\n",
    "date,amount,type\n2026-01-01,10,unknown\n",
    "date,debit,credit\n2026-01-01,10,20\n",
    "date,date,amount\n2026-01-01,2026-01-01,10\n",
    "date,amount\n2026-01-01,10,extra\n",
    'date,amount\n2026-01-01,"100\n',
    "amount\n10\n",
    "date,amount\n",
])
def test_structural_and_row_validation(text):
    with pytest.raises(StatementError):
        report(text)


def test_missing_months_are_not_zero_and_do_not_receive_score():
    data = report("date,amount\n2026-01-01,100\n2026-01-02,-20\n2026-03-01,200\n2026-03-02,-30\n2026-04-01,100\n2026-04-02,-20\n")
    assert data["quality"]["missing_months"] == ["2026-02"]
    assert len(data["monthly"]) == 3
    assert data["review"]["score"] is None
    assert data["metrics"]["average_monthly_net"] == 110


def test_one_sided_and_short_data_are_not_given_a_confident_score():
    data = report("date,amount\n2026-01-01,100\n")
    assert data["review"]["score"] is None
    assert data["metrics"]["coverage_ratio"] is None
    assert data["metrics"]["inflow_cv"] is None


def test_duplicate_definition_requires_description_and_signed_amount():
    data = report("date,amount,description\n2026-01-01,100,invoice\n2026-01-01,100,invoice\n2026-01-01,100,other\n2026-01-01,-100,invoice\n")
    duplicates = [f for f in data["flags"] if f["kind"] == "duplicate"]
    assert len(duplicates) == 1 and duplicates[0]["rows"] == [2, 3]
    assert data["flagged_transactions"] == 2


def test_large_amount_flag_is_direction_specific_and_inspectable():
    text = "date,amount,description\n" + "".join(f"2026-01-{i+1:02d},{100+i*10},sale{i}\n" for i in range(9)) + "2026-01-20,10000,sale-large\n"
    flags = report(text)["flags"]
    assert len([f for f in flags if f["kind"] == "outlier"]) == 1
    assert "threshold" in next(f for f in flags if f["kind"] == "outlier")["detail"]


def test_typed_negative_credit_is_normalized_and_reported():
    data = report("date,amount,type\n2026-01-01,-100,cr\n")
    assert data["metrics"]["inflow"] == 100
    assert data["quality"]["sign_normalizations"] == 1


def test_recurring_payroll_is_explained_instead_of_flagged_for_magnitude():
    text = "date,amount,description\n" + "".join(f"2026-{m:02d}-{d:02d},{a},{desc}\n" for m in range(1, 5)
            for d, a, desc in [(1, 200000, "Client"), (3, -80000, "Payroll"), (5, -1000, "Hosting"), (7, -1500, "Utilities")])
    data = report(text)
    assert any(r["description"] == "Payroll" for r in data["recurring"])
    payroll_rows = {t["row"] for t in data["transactions"] if t["description"] == "Payroll"}
    assert not any(payroll_rows.intersection(f["rows"]) for f in data["flags"] if f["kind"] == "outlier")


def test_ambiguous_comma_decimal_is_rejected():
    with pytest.raises(StatementError):
        report('date,amount\n2026-01-01,"1,23"\n')
    assert report('date,amount\n2026-01-01,"1,00,000.25"\n')["metrics"]["inflow"] == 100000.25


def test_gross_statement_limit_protects_cent_precision():
    with pytest.raises(StatementError, match="cent-level"):
        report("date,amount\n2026-01-01,900000000000\n2026-01-02,900000000000\n")


def test_currency_mismatch_is_rejected():
    with pytest.raises(StatementError):
        report("date,amount,currency\n2026-01-01,10,USD\n")
    with pytest.raises(StatementError):
        report("date,amount\n2026-01-01,$100\n")


def test_comparison_normalizes_duration_and_rejects_currency_mismatch():
    a = report("date,amount\n2026-01-01,100\n2026-02-01,100\n")
    b = report("date,amount\n2025-01-01,100\n")
    a["id"], b["id"] = "a", "b"
    comparison = compare_reports(a, b)
    assert comparison["rows"][0]["delta"] == 0
    b["currency"] = "USD"
    with pytest.raises(StatementError):
        compare_reports(a, b)


def test_zero_rate_payment_and_nonzero_rate():
    data = report("date,amount\n2026-01-01,1000\n2026-01-02,-100\n")
    assert repayment(1200, 0, 12, data)["monthly_payment"] == 100
    result = repayment(100000, 12, 12, data)
    assert result["monthly_payment"] == 8884.88
    assert result["total_interest"] > 0
