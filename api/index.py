from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
import json
from statistics import mean

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_PATH = Path(__file__).resolve().parents[1] / "q-vercel-latency.json"


def load_data():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def percentile(values, p):
    if not values:
        return None
    vals = sorted(values)
    if len(vals) == 1:
        return float(vals[0])

    k = (len(vals) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(vals) - 1)

    if f == c:
        return float(vals[f])

    return float(vals[f] * (c - k) + vals[c] * (k - f))


class Req(BaseModel):
    regions: list[str]
    threshold_ms: float


@app.post("/api/latency")
def latency(req: Req):
    data = load_data()

    # Most likely the JSON is a list of records.
    # Each record should contain region, latency, and uptime fields.
    if isinstance(data, dict):
        records = data.get("records", data.get("data", []))
    else:
        records = data

    result = {}

    for region in req.regions:
        region_rows = [
            r for r in records
            if str(r.get("region", "")).lower() == region.lower()
        ]

        latencies = [
            float(r.get("latency_ms", r.get("latency", 0)))
            for r in region_rows
        ]
        uptimes = [
            float(r.get("uptime", r.get("uptime_pct", 0)))
            for r in region_rows
        ]

        breaches = sum(1 for x in latencies if x > req.threshold_ms)

        result[region] = {
            "avg_latency": round(mean(latencies), 3) if latencies else 0,
            "p95_latency": round(percentile(latencies, 95), 3) if latencies else 0,
            "avg_uptime": round(mean(uptimes), 3) if uptimes else 0,
            "breaches": breaches,
        }

    return result