import os

from fastapi.testclient import TestClient
from main import app, convert_to_fiat  

# creating a test log file so my coe doesnt change the original test file
os.environ["CRYPTO_TRANSACTION_LOG"] = "test_transactions.log"

client = TestClient(app)


def test_convert_success(monkeypatch):
    """Test successful conversion with mock rate"""

    # mock the CoinGecko conversion function
    def mock_convert_to_fiat(crypto_currency, amount):
        return 1200.0, 1200.0 * amount

    monkeypatch.setattr("main.convert_to_fiat", mock_convert_to_fiat)

    payload = {
        "amount_in_crypto": 2.0,
        "crypto_type": "USDT",
        "recipient_bank": "Zenith Bank"
    }

    response = client.post("/convert", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["crypto_type"] == "USDT"
    assert data["conversion_rate"] == 1200.0
    assert data["final_amount_naira"] == 2400.0
    assert "transaction_id" in data
    assert "timestamp" in data


def test_convert_failure(monkeypatch):
    """Test when unsupported crypto is used"""

    def mock_convert_to_fiat(crypto_currency, amount):
        return None, None

    monkeypatch.setattr("main.convert_to_fiat", mock_convert_to_fiat)

    payload = {
        "amount_in_crypto": 1.0,
        "crypto_type": "FAKECOIN",
        "recipient_bank": "GTBank"
    }

    response = client.post("/convert", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported crypto type"


def test_transaction_lookup(monkeypatch):
    """Test transaction creation and retrieval"""

    def mock_convert_to_fiat(crypto_currency, amount):
        return 1000.0, 1000.0 * amount

    monkeypatch.setattr("main.convert_to_fiat", mock_convert_to_fiat)

    payload = {
        "amount_in_crypto": 1.0,
        "crypto_type": "BTC",
        "recipient_bank": "Access Bank"
    }

    # Create a new transaction
    response = client.post("/convert", json=payload)
    assert response.status_code == 200
    tx_id = response.json()["transaction_id"]

    # Retrieve it back
    response = client.get(f"/transactions/{tx_id}")
    assert response.status_code == 200
    data = response.json()

    assert data["transaction_id"] == tx_id
    assert data["recipient_bank"] == "Access Bank"
