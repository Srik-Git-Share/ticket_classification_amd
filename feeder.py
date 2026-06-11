"""Feeds tickets to the API one at a time to simulate an incoming stream.

Examples:
  python feeder.py                 # one pass, organic 1-4s gaps
  python feeder.py --rate 30       # ~30 tickets/min
  python feeder.py --loop --shuffle
"""
import argparse
import json
import random
import time
from pathlib import Path

import requests

from config import settings

DATA = Path(__file__).resolve().parent / "data" / "tickets.json"


def run(rate=None, loop=False, shuffle=False):
    tickets = json.loads(DATA.read_text())
    while True:
        order = list(tickets)
        if shuffle:
            random.shuffle(order)
        for t in order:
            try:
                r = requests.post(f"{settings.API_BASE}/tickets", json=t, timeout=10)
                print(f"POST {r.status_code}  {t['subject'][:60]}")
            except Exception as e:
                print("error:", e)
            delay = 60.0 / rate if rate else random.uniform(1.0, 4.0)
            time.sleep(delay)
        if not loop:
            break


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=None, help="tickets per minute")
    ap.add_argument("--loop", action="store_true", help="replay forever")
    ap.add_argument("--shuffle", action="store_true", help="randomize order each pass")
    args = ap.parse_args()
    run(rate=args.rate, loop=args.loop, shuffle=args.shuffle)