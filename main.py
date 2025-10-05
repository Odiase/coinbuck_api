from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from uuid import uuid4
from datetime import datetime, timezone
import json
import os
import random
import time
import requests
from dotenv import load_dotenv


app = FastAPI(title="CoinBucks Crypto to Naira API System")

# getting my environment variables
load_dotenv()
COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY")
LOGFILE = os.environ.get("CRYPTO_TRANSACTION_LOG", "transactions.log")
CACHE_FILE = "rate_cache.json"
CACHE_TTL = 60  # in seconds
FIAT_CURRENCY = "NGN"

url = "https://api.coingecko.com/api/v3/simple/price"


#                        My Helper Functions
def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r") as f:
            return json.load(f)
    return {}

def save_cache(cache):
    with open(CACHE_FILE, "w") as f:
        json.dump(cache, f)


def convert_to_fiat(crypto_currency, amount):
    crypto_currency = crypto_currency.lower()
    now = time.time()
    cache = load_cache()

    if crypto_currency in cache:
        cached = cache[crypto_currency]
        if now - cached["timestamp"] < CACHE_TTL:
            rate = cached["rate"]
            print("Using cached rate")
            return rate, rate * amount

    params = {"ids": crypto_currency, "vs_currencies": FIAT_CURRENCY.lower()}
    headers = {"x-cg-demo-api-key": f"{COINGECKO_API_KEY}"}

    try:
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status()
        data = response.json()
        rate = data[crypto_currency][FIAT_CURRENCY.lower()]
        cache[crypto_currency] = {"rate": rate, "timestamp": now}
        save_cache(cache)
        return rate, rate * amount
    except Exception as e:
        print("API error:", e)

        # fallback: return cached rate even if expired
        if crypto_currency in cache:
            return cache[crypto_currency]["rate"], cache[crypto_currency]["rate"] * amount
        return None, None


#                       Models for Transaction format
class TransactionRequest(BaseModel):
    amount_in_crypto: float
    crypto_type: str
    recipient_bank: str

class TransactionResponse(BaseModel):
    transaction_id: str
    crypto_type: str
    amount_in_crypto: float
    conversion_rate: float
    final_amount_naira: float
    recipient_bank: str
    status: str
    timestamp: str


#                         Utilities
def log_record(record: dict):
    try:
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")
    except Exception as e:
        print("Logging error:", e)



#                     Endpoints
@app.post("/convert", response_model=TransactionResponse)
async def convert(req: TransactionRequest, request: Request):
    rate, fiat_value = convert_to_fiat(req.crypto_type, req.amount_in_crypto)

    if not rate:
        raise HTTPException(status_code=400, detail="Unsupported crypto type")

    

    tx_id = str(uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    response_data = {
        "transaction_id": tx_id,
        "crypto_type": req.crypto_type.upper(),
        "amount_in_crypto": req.amount_in_crypto,
        "conversion_rate": rate,
        "final_amount_naira": fiat_value,
        "recipient_bank": req.recipient_bank,
        "status": "success",
        "timestamp": timestamp,
    }

    # Log request and the response
    log_record({"request": req.model_dump(), "response": response_data, "at": timestamp})

    return response_data


@app.get("/transactions/{tx_id}")
async def get_transaction(tx_id: str):
    """retrieves a past transaction from the log file by transaction_id"""

    if not os.path.exists(LOGFILE):
        raise HTTPException(status_code=404, detail="No transaction log found")

    with open(LOGFILE, "r", encoding="utf-8") as f:
        for line in f:
            record = json.loads(line)
            if record.get("response", {}).get("transaction_id") == tx_id:
                return record["response"]

    raise HTTPException(status_code=404, detail="Transaction not found")
