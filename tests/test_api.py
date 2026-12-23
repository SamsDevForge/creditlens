import csv
import io
import os
import time
import pytest
from fastapi.testclient import TestClient
from creditlens.backend.main import create_app

HEADERS = {"X-CreditLens-Request": "1"}
CSV = b"date,description,amount,type\n2026-01-01,Sale,1000,credit\n2026-01-02,Rent,-250,debit\n"


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "data")


@pytest.fixture
def client(app):
    return TestClient(app, headers=HEADERS)


def upload(client, text=CSV, currency="INR"):
    return client.post("/api/upload", files={"file": ("statement.csv", text, "text/csv")},
                       data={"company": "Test company", "currency": currency, "date_order": "DMY"})


def test_complete_upload_review_export_delete_flow(client):
    created = upload(client)
    assert created.status_code == 201
    report = created.json()
    assert report["metrics"]["net"] == 750
    key = report["id"]
    assert client.get("/api/statements").json()["items"][0]["id"] == key
    assert client.get(f"/api/statements/{key}").json()["source_sha256"]
    assert client.get(f"/api/statements/{key}/export").json()["metrics"]["outflow"] == 250
    assert client.delete(f"/api/statements/{key}").status_code == 200
    assert client.get(f"/api/statements/{key}").status_code == 404


def test_statements_are_isolated_between_cookie_workspaces(client, app):
    key = upload(client).json()["id"]
    stranger = TestClient(app, headers=HEADERS)
    assert stranger.get("/api/statements").json()["items"] == []
    for suffix in ["", "/export", "/transactions"]:
        assert stranger.get(f"/api/statements/{key}{suffix}").status_code == 404
    assert stranger.delete(f"/api/statements/{key}").status_code == 404


def test_path_identifiers_cannot_read_arbitrary_files(client):
    assert client.get("/api/statements/not-a-valid-file/export").status_code == 404
    assert client.get("/api/not-a-route").status_code == 404


def test_origin_and_custom_header_protect_mutations(app, client):
    raw = TestClient(app)
    assert raw.post("/api/sample").status_code == 403
    assert client.post("/api/sample", headers={"Origin": "https://unrelated.example"}).status_code == 403
    assert client.post("/api/sample", headers={"Origin": "http://testserver"}).status_code == 201


def test_invalid_upload_has_actionable_rows_and_no_saved_result(client):
    response = upload(client, b"date,amount\n2026-01-01,not-money\n")
    assert response.status_code == 422
    assert response.json()["issues"][0]["row"] == 2
    assert client.get("/api/statements").json()["items"] == []


def test_size_format_and_blank_name(client):
    assert upload(client, b"x" * (5 * 1024 * 1024 + 1)).status_code == 413
    pdf = client.post("/api/upload", files={"file": ("file.pdf", b"%PDF", "application/pdf")}, data={"company": "X"})
    assert pdf.status_code == 415
    assert client.post("/api/upload", files={"file": ("x.csv", CSV)}, data={"company": "   "}).status_code == 422


def test_search_filter_pagination_and_csv_formula_escape(client):
    key = upload(client, b"date,description,amount\n2026-01-01,=SUM(1),100\n2026-01-02,Payroll,-25\n").json()["id"]
    result = client.get(f"/api/statements/{key}/transactions", params={"q": "Payroll", "direction": "outflow"}).json()
    assert result["total"] == 1 and result["items"][0]["row"] == 3
    assert client.get(f"/api/statements/{key}/transactions?per_page=1000").status_code == 422
    exported = client.get(f"/api/statements/{key}/export?format=csv").text.lstrip("\ufeff")
    rows = list(csv.reader(io.StringIO(exported)))
    assert rows[1][1] == "'=SUM(1)"


def test_expiry_clears_records(client, app):
    key = upload(client).json()["id"]
    with app.state.store.connect() as db:
        db.execute("UPDATE statements SET created = ?", (time.time() - 90000,))
    assert client.get(f"/api/statements/{key}").status_code == 404
    assert client.get("/api/statements").json()["items"] == []


def test_scenario_validation_and_ai_consent(client, monkeypatch):
    key = upload(client).json()["id"]
    assert client.post(f"/api/statements/{key}/scenario", json={"principal": 1200, "annual_rate": 0, "months": 12}).json()["monthly_payment"] == 100
    assert client.post(f"/api/statements/{key}/scenario", json={"principal": 0, "annual_rate": 10, "months": 12}).status_code == 422
    assert client.post(f"/api/statements/{key}/narrative", json={}).status_code == 422
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert client.post(f"/api/statements/{key}/narrative", json={"consent": True}).status_code == 503
    assert client.get(f"/api/statements/{key}").json()["metrics"]["net"] == 750


def test_sample_template_and_csp(client):
    sample = client.post("/api/sample")
    assert sample.status_code == 201 and sample.json()["sample"] is True
    assert sample.json()["quality"]["observed_months"] == 6
    assert client.get("/api/template").text.startswith("date,description")
    page = client.get("/")
    assert "Statement workspace" in page.text
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert "HttpOnly" in sample.headers["set-cookie"]
    assert client.get("/static/app.js").status_code == 200


def test_optional_ai_only_shares_aggregates(client, monkeypatch):
    import httpx
    from creditlens.backend import main
    key = upload(client).json()["id"]
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    real_client = httpx.AsyncClient
    captured = []
    def handler(request):
        import json
        body = json.loads(request.content)
        aggregate = json.loads(body["contents"][0]["parts"][0]["text"])
        assert "company" not in aggregate and "transactions" not in aggregate
        assert "Test company" not in request.content.decode() and "Rent" not in request.content.decode()
        captured.append(aggregate)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Recorded net cash flow was positive."}]}}]})
    monkeypatch.setattr(main.httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    response = client.post(f"/api/statements/{key}/narrative", json={"consent": True})
    assert response.status_code == 200 and captured[0]["metrics"]["net"] == 750


def test_ai_provider_failure_does_not_leak_provider_response(client, monkeypatch):
    import httpx
    from creditlens.backend import main
    key = upload(client).json()["id"]
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(403, text="provider-sensitive-error-content"))
    monkeypatch.setattr(main.httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs))
    response = client.post(f"/api/statements/{key}/narrative", json={"consent": True})
    assert response.status_code == 502 and "provider-sensitive" not in response.text

def test_market_validation(client, monkeypatch):
    assert client.post("/api/market?symbol=AAPL,MSFT").status_code == 422
    monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
    assert client.post("/api/market?symbol=AAPL").status_code == 503


def test_direct_quotes(client, monkeypatch):
    import httpx
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key-not-real")
    calls = []

    async def quote(self, url, *, params, headers):
        calls.append(params["symbol"])
        return httpx.Response(200, request=httpx.Request("GET", url), json={
            "meta": {"symbol": params["symbol"], "exchange": "NASDAQ", "currency": "USD"},
            "values": [{"datetime": "2026-01-05 15:00:00", "close": "120.50"}]})

    monkeypatch.setattr(httpx.AsyncClient, "get", quote)
    for _ in range(2):
        assert client.post("/api/market?symbol=AAPL").json()["points"][0]["price"] == 120.5
    assert calls == ["AAPL"]
    for i in range(7):
        assert client.post(f"/api/market?symbol=T{i}").status_code == 200
    assert client.post("/api/market?symbol=MSFT").status_code == 429
    assert client.post("/api/market?symbol=AAPL").status_code == 200


def test_stock_summary_matches_chart_and_reuses_result(client, monkeypatch):
    import httpx
    import json
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key-not-real")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    real_client = httpx.AsyncClient
    calls = []

    def handler(request):
        if request.url.host == "api.twelvedata.com":
            return httpx.Response(200, json={
                "meta": {"symbol": "AAPL", "exchange": "NASDAQ", "currency": "USD"},
                "values": [{"datetime": "2026-01-05 15:01:00", "close": "105"},
                           {"datetime": "2026-01-05 15:00:00", "close": "100"}]})
        facts = json.loads(json.loads(request.content)["contents"][0]["parts"][0]["text"])
        assert facts["change_percent"] == 5 and facts["latest_close"] == 105
        assert facts["rising_steps"] == 1 and "points" not in facts
        calls.append(facts)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "AAPL gained 5%."}]}}]})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    quote = client.post("/api/market?symbol=AAPL").json()
    path = "/api/market/analysis?symbol=AAPL&revision="
    assert client.post(path + "0" * 64).status_code == 409
    for _ in range(2):
        assert client.post(path + quote["revision"]).json()["text"] == "AAPL gained 5%."
    assert len(calls) == 1
