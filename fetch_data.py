#!/usr/bin/env python3
"""
Hakee Discogsista vinyylien tiedot ja tallentaa historian sivua varten.

  data/collection.json  oman kokoelman vinyylit: halvin hinta päivittäin sekä
                        tieto, onko levy ollut myynnissä kertaakaan seurannan aikana
  data/finland.json     Suomessa julkaistut vinyylit: halutuimmat ja kuumimmat,
                        toivelista- ja omistajamäärät sekä halvin hinta päivittäin

Asetukset ympäristömuuttujina:
  DISCOGS_TOKEN     henkilökohtainen token (pakollinen: Discogsin haku vaatii sen)
  DISCOGS_USERNAME  oma käyttäjätunnus (kokoelman pitää olla julkinen)
  DISCOGS_CURRENCY  esim. EUR (oletus)
  FI_WANTED         montako halutuinta kotimaista seurataan (oletus 300)
  FI_HOT            montako kuuminta kotimaista seurataan (oletus 100)

Vain Pythonin vakiokirjasto, ei asennettavaa.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

API = "https://api.discogs.com"
USER_AGENT = "VinyyliseurantaWidget/2.0 +https://github.com/"
TOKEN = os.environ.get("DISCOGS_TOKEN", "").strip()
USERNAME = os.environ.get("DISCOGS_USERNAME", "").strip()
CURRENCY = (os.environ.get("DISCOGS_CURRENCY") or "EUR").strip().upper()
FI_WANTED = int(os.environ.get("FI_WANTED") or 300)
FI_HOT = int(os.environ.get("FI_HOT") or 100)

DATA = Path(__file__).parent / "data"
DELAY = 1.1          # Discogs: 60 pyyntöä/min tokenilla
DAILY_DAYS = 120     # näin monta päivää säilytetään päivän tarkkuudella,
KEEP_DAYS = 800      # vanhemmista yksi piste viikossa, tätä vanhemmat pois
DROP_AFTER = 60      # kotimainen levy poistetaan, jos se ei ole ollut listoilla näin moneen päivään

TODAY = datetime.now(timezone.utc).date()
TODAY_S = TODAY.isoformat()


def get(path, params=None):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": USER_AGENT, "Authorization": f"Discogs token={TOKEN}"}
    for _ in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                time.sleep(DELAY)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(60)
                continue
            if e.code == 404:
                return None
            raise
        except urllib.error.URLError:
            time.sleep(5)
    return None


def load(name, default):
    f = DATA / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default


def save(name, obj):
    DATA.mkdir(exist_ok=True)
    obj["updated"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    obj["currency"] = CURRENCY
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def thin(points):
    """Päivittäiset pisteet DAILY_DAYS ajalta, sitä vanhemmista viikon viimeinen."""
    daily_from = (TODAY - timedelta(days=DAILY_DAYS)).isoformat()
    oldest = (TODAY - timedelta(days=KEEP_DAYS)).isoformat()
    out, weeks = [], {}
    for p in sorted(points, key=lambda p: p["d"]):
        if p["d"] < oldest:
            continue
        if p["d"] >= daily_from:
            out.append(p)
        else:
            weeks[date.fromisoformat(p["d"]).isocalendar()[:2]] = p
    return sorted(list(weeks.values()) + out, key=lambda p: p["d"])


def add_point(rec, point):
    pts = [p for p in rec.get("points", []) if p["d"] != TODAY_S]
    pts.append({"d": TODAY_S, **point})
    rec["points"] = thin(pts)


def lowest_price(rid):
    s = get(f"/marketplace/stats/{rid}", {"curr_abbr": CURRENCY}) or {}
    low = s.get("lowest_price") or {}
    return (round(float(low["value"]), 2) if low.get("value") is not None else None,
            s.get("num_for_sale"), bool(s.get("blocked_from_sale")))


def artists(info):
    return ", ".join(a.get("name", "") for a in info.get("artists", []))


# ---------- 1) oma kokoelma ----------

def update_collection():
    store = load("collection.json", {"releases": {}})
    seen = {}
    page = 1
    while True:
        d = get(f"/users/{USERNAME}/collection/folders/0/releases", {"page": page, "per_page": 100})
        if not d:
            break
        for it in d.get("releases", []):
            info = it.get("basic_information", {})
            if not any(f.get("name") == "Vinyl" for f in info.get("formats", [])):
                continue
            rid = str(it["id"])
            seen[rid] = {"title": info.get("title", ""), "artist": artists(info),
                         "year": info.get("year") or None, "thumb": info.get("thumb", ""),
                         "url": f"https://www.discogs.com/release/{rid}"}
        if page >= d.get("pagination", {}).get("pages", 1):
            break
        page += 1

    # Seurannan alku: aikaisin tallennettu havainto
    first_dates = [v["points"][0]["d"] for v in store["releases"].values() if v.get("points")]
    store["tracking_since"] = min(first_dates + [store.get("tracking_since", TODAY_S), TODAY_S])

    # Ei myynnissä -listalta lähteneet. Ensimmäisellä kerralla täydennetään historiasta:
    # levy, jonka ensimmäinen hinta on seurannan alun jälkeen, tuli myyntiin sinä päivänä.
    left = store.setdefault("left", [])
    if not store.get("left_backfilled"):
        for rid, v in store["releases"].items():
            pts = v.get("points") or []
            if pts and pts[0]["d"] > store["tracking_since"] and not any(x["id"] == rid for x in left):
                left.append({"id": rid, "d": pts[0]["d"], "why": "myyntiin", "p": pts[0].get("p"),
                             **{k: v.get(k) for k in ("title", "artist", "year", "url")}})
        store["left_backfilled"] = True

    def never_for_sale(v):
        return v.get("ever_for_sale") is False or (v.get("ever_for_sale") is None and not v.get("points"))

    # kokoelmasta poistetut levyt pois (ja kirjataan lähteneiksi, jos olivat Ei myynnissä -listalla)
    for rid, v in store["releases"].items():
        if rid not in seen and never_for_sale(v):
            left.append({"id": rid, "d": TODAY_S, "why": "poistettu kokoelmasta", "p": None,
                         **{k: v.get(k) for k in ("title", "artist", "year", "url")}})
    store["releases"] = {k: v for k, v in store["releases"].items() if k in seen}
    print(f"Kokoelma: {len(seen)} vinyyliä")
    for i, (rid, meta) in enumerate(seen.items(), 1):
        rec = store["releases"].setdefault(rid, {"points": []})
        rec.update(meta)
        price, n, blocked = lowest_price(rid)
        rec["for_sale"] = n or 0
        rec["blocked"] = blocked
        # Seuranta: onko levy ollut myynnissä edes kerran seurannan aikana
        rec.setdefault("tracked_since", rec["points"][0]["d"] if rec.get("points") else TODAY_S)
        was_never = "ever_for_sale" in rec and never_for_sale(rec)
        if price is not None or (n or 0) > 0 or rec.get("points"):
            rec["ever_for_sale"] = True
            if was_never:  # oli Ei myynnissä -listalla, tuli nyt myyntiin
                left.append({"id": rid, "d": TODAY_S, "why": "myyntiin", "p": price,
                             **{k: meta.get(k) for k in ("title", "artist", "year", "url")}})
        rec.setdefault("ever_for_sale", False)
        if price is not None:
            add_point(rec, {"p": price})
        else:
            rec["points"] = thin(rec.get("points", []))
        rec["has_price_today"] = price is not None
        print(f"  [{i}/{len(seen)}] {meta['artist']} – {meta['title']}: {price}")
    # lähteneet säilytetään vuoden, uusimmat ensin
    keep_from = (TODAY - timedelta(days=365)).isoformat()
    store["left"] = sorted([x for x in left if x["d"] >= keep_from], key=lambda x: x["d"], reverse=True)
    save("collection.json", store)


# ---------- 2) kotimaiset vinyylit ----------

def search_fi(sort, limit):
    out = []
    page = 1
    while len(out) < limit:
        d = get("/database/search", {"type": "release", "country": "Finland", "format": "Vinyl",
                                      "sort": sort, "sort_order": "desc",
                                      "per_page": 100, "page": page})
        if not d or not d.get("results"):
            break
        out += d["results"]
        if page >= d.get("pagination", {}).get("pages", 1):
            break
        page += 1
    return out[:limit]


def split_title(t):
    a, sep, b = t.partition(" - ")
    return (a, b) if sep else ("", t)


def update_finland():
    store = load("finland.json", {"releases": {}})
    wanted = search_fi("want", FI_WANTED)
    hot = search_fi("hot", FI_HOT)
    store["hot"] = [str(r["id"]) for r in hot]           # kuumimmat tämän päivän järjestyksessä
    store["wanted"] = [str(r["id"]) for r in wanted]

    pool = {}
    for r in wanted + hot:
        pool[str(r["id"])] = r
    print(f"Kotimaiset: {len(pool)} vinyyliä seurannassa")

    for i, (rid, r) in enumerate(pool.items(), 1):
        artist, title = split_title(r.get("title", ""))
        rec = store["releases"].setdefault(rid, {"points": []})
        rec.update({"title": title, "artist": artist, "year": r.get("year") or None,
                    "label": (r.get("label") or [""])[0], "thumb": r.get("thumb", ""),
                    "url": f"https://www.discogs.com/release/{rid}", "last_seen": TODAY_S})
        comm = r.get("community") or {}
        price, n, _ = lowest_price(rid)
        point = {"w": comm.get("want", 0), "h": comm.get("have", 0)}
        if price is not None:
            point["p"] = price
        add_point(rec, point)
        rec["for_sale"] = n or 0
        print(f"  [{i}/{len(pool)}] {artist} – {title}: want {point['w']}, have {point['h']}, {price}")

    cutoff = (TODAY - timedelta(days=DROP_AFTER)).isoformat()
    store["releases"] = {k: v for k, v in store["releases"].items() if v.get("last_seen", "") >= cutoff}
    save("finland.json", store)


def main():
    if not TOKEN:
        sys.exit("DISCOGS_TOKEN puuttuu.")
    if USERNAME:
        update_collection()
    else:
        print("DISCOGS_USERNAME puuttuu, kokoelma ohitetaan.")
    update_finland()


if __name__ == "__main__":
    main()
