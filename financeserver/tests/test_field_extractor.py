from extraction.field_extractor import extract_fields


def test_text_extraction_uses_uk_date_order():
    transactions = extract_fields("01/06/2026 Tesco 12.34", "pdf")

    assert len(transactions) == 1
    assert transactions[0]["date"] == "2026-06-01"
    assert transactions[0]["description"] == "Tesco"
    assert transactions[0]["amount_pence"] == 1234
    assert transactions[0]["category"] == "Groceries"


def test_csv_extraction_handles_debit_and_credit_columns():
    rows = [
        {
            "Date": "02/06/2026",
            "Description": "Employer payroll",
            "Money Out": "",
            "Money In": "2500.00",
        },
        {
            "Date": "03/06/2026",
            "Description": "Aldi",
            "Money Out": "21.99",
            "Money In": "",
        },
    ]

    transactions = extract_fields(rows, "csv")

    assert [tx["direction"] for tx in transactions] == ["income", "expense"]
    assert [tx["amount_pence"] for tx in transactions] == [250000, 2199]
    assert [tx["date"] for tx in transactions] == ["2026-06-02", "2026-06-03"]
