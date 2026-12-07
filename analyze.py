"""python analyze.py PATH_TO_OWNER_CSV"""
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

data = Path(sys.argv[1])


def read(name):
    with (data / (name + ".csv")).open(encoding="utf-8-sig", newline="") as source:
        yield from csv.reader(source, delimiter=";")


products = {r[0]: r[1] for r in read("product")}
periods = {r[0]: r[1] for r in read("product_periods")}
print("Trial config (product, days):", [(products[r[1]], r[6]) for r in read("product_trial")])
orders = {}
history = defaultdict(list)
states = Counter()
plans = Counter()
for oid, uid, product, amount, status, created, updated, prepaid, trial, period, provider in read("orders"):
    assert oid not in orders
    orders[oid] = (uid, product, status)
    time = datetime.fromisoformat(created)
    history[uid].append((time, status, trial))
    states[status, trial] += 1
    if status == "paid" and trial == "f":
        plans[products[product], periods.get(period, period)] += 1

links = Counter()
matched = set()
for row in read("subscribe"):
    order = orders.get(row[5])
    if order is None:
        links["missing order"] += 1
    elif order[:2] != (row[1], row[2]):
        links["different account/product"] += 1
    else:
        matched.add(row[5])
        links[order[2]] += 1

end = max(t for seq in history.values() for t, _, _ in seq)
start = min(t for seq in history.values() for t, _, _ in seq)
buyers = Counter()
followup = Counter()
delays = []
for seq in history.values():
    seq.sort()
    trials = [t for t, s, flag in seq if s == "paid" and flag == "t"]
    purchases = [t for t, s, flag in seq if s == "paid" and flag == "f"]
    if purchases:
        prior = bool(trials and trials[0] < purchases[0])
        buyers["prior trial" if prior else "no prior trial"] += 1
        if prior:
            delays.append((purchases[0] - trials[0]).total_seconds() / 86400)
    if trials and trials[0] <= end - timedelta(days=7) and not any(t <= trials[0] for t in purchases):
        followup["trial eligible"] += 1
        followup["bought within 7d"] += any(t <= trials[0] + timedelta(days=7) for t in purchases)
    ordinary = [(t, s) for t, s, flag in seq if flag == "f"]
    if ordinary and ordinary[0][1] == "failed" and ordinary[0][0] <= end - timedelta(days=7):
        followup["first failed eligible"] += 1
        followup["recovered within 7d"] += any(ordinary[0][0] < t <= ordinary[0][0] + timedelta(days=7)
                                               and s == "paid" for t, s in ordinary)

print("Orders, accounts, dates:", len(orders), len(history), start, end)
print("Order status and trial flag:", states)
print("Subscription links, distinct matched orders:", links, len(matched))
print("Buyers:", buyers, "median days:", median(delays))
print("Seven-day cohorts:", followup)
print("Paid ordinary orders:", plans)
