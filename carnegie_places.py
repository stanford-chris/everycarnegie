#!/usr/bin/env python3
"""
carnegie_places.py — find Google's own Maps entry for each postable library.

One Places API (New) text search per library, keeping the place ID only when
Google's address has the roster's street number, street and town. Anything else
is recorded as no match and the post keeps the coordinate pin. Only the place ID
is stored (data/google_places.json), never Google's name or address.

The key is a Maps Demo Key (100 lookups a day, no billing) in the Keychain as
google-maps-demo-key, so a run stops at 95 and the next day's carries on.
Libraries not yet posted go first.

Usage:
    python3 carnegie_places.py              # up to 95 lookups
    python3 carnegie_places.py --count 5
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import date

import carnegie_post_preview as cp

STATE = os.path.join(cp.DATA, "post_state.json")
DAILY = 95
ORDINALS = {w: n for n, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)}
NOT_A_STREET_NAME = set(
    "n s e w ne nw se sw north south east west st street sts str ave av avenue rd road "
    "blvd boulevard dr drive ln lane pl place pkwy parkway hwy highway sq square ct court "
    "cir circle ter terrace way mt ft".split())


def words(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in ORDINALS:
            w = str(ORDINALS[w])
        w = re.sub(r"^(\d+)(?:st|nd|rd|th)$", r"\1", w)
        out.append(w)
    return out


def street_of(address):
    """('123', {'3'}) from '123 W. 3rd St.'; None when there is nothing to check."""
    m = re.match(r"\s*(\d+)[A-Za-z]?\b[^,]*", address or "")
    if not m:
        return None
    names = {w for w in words(m.group(0))[1:] if w not in NOT_A_STREET_NAME}
    return (m.group(1), names) if names else None


def matches(row, found_address):
    street = street_of(row["address"])
    if not street:
        return False
    number, names = street
    town = " ".join(words(row["city"]))
    if f" {town} " not in f" {' '.join(words(found_address))} ":
        return False
    for segment in found_address.split(","):
        w = words(segment)
        if number in w and names & set(w[w.index(number) + 1:]):
            return True
    return False


def query_for(row):
    address = row["address"].strip()
    parts = ["Carnegie Library", address]
    if row["city"].strip().lower() not in address.lower():
        parts += [row["city"].strip(), cp.region_of(row)]
    return ", ".join(p for p in parts if p)


def search(query, key):
    req = urllib.request.Request(
        "https://places.googleapis.com/v1/places:searchText",
        data=json.dumps({"textQuery": query}).encode(),
        headers={"Content-Type": "application/json", "X-Goog-Api-Key": key,
                 "X-Goog-FieldMask": "places.id,places.formattedAddress"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("places", [])


def save(store):
    tmp = cp.PLACES + ".tmp"
    with open(tmp, "w") as f:
        json.dump(store, f, indent=1, sort_keys=True)
    os.replace(tmp, cp.PLACES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=DAILY)
    args = ap.parse_args()

    store = cp.places()
    posted = set()
    if os.path.exists(STATE):
        with open(STATE) as f:
            posted = set(json.load(f).get("posted", []))
    with open(cp.IMAGES) as f:
        rows = [r for r in csv.DictReader(f) if r["postable"] == "yes"]
    todo = [r for r in rows
            if cp.library_id(r) not in store and street_of(r["address"])]
    todo.sort(key=lambda r: cp.library_id(r) in posted)
    if not todo:
        print(f"{date.today()}: nothing left to look up")
        return 0

    key = subprocess.run(
        ["security", "find-generic-password", "-s", "google-maps-demo-key", "-w"],
        capture_output=True, text=True, check=True).stdout.strip()
    done = kept = 0
    status = 0
    for r in todo[:min(args.count, DAILY)]:
        try:
            found = search(query_for(r), key)
        except Exception as e:                      # quota, key, network
            print(f"{date.today()}: stopped after {done}: {e}", file=sys.stderr)
            status = 1
            break
        hit = next((p["id"] for p in found
                    if matches(r, p.get("formattedAddress", ""))), None)
        store[cp.library_id(r)] = {"place_id": hit, "checked": date.today().isoformat()}
        save(store)
        done += 1
        kept += bool(hit)
    print(f"{date.today()}: {done} looked up, {kept} matched, {len(todo) - done} left")
    return status


if __name__ == "__main__":
    sys.exit(main())
