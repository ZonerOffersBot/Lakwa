"""
Swiggy public (dapi) client - verified endpoints only.
Run: python3 swiggy_api.py list --lat 12.93 --lng 77.62
     python3 swiggy_api.py search biryani --lat 12.93 --lng 77.62
     python3 swiggy_api.py suggest pizza --lat 12.93 --lng 77.62
     python3 swiggy_api.py landing --lat 12.93 --lng 77.62
"""
import argparse, asyncio, json, random, sys, uuid
import aiohttp

BASE = "https://www.swiggy.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")

HEADERS = {
    "User-Agent": UA,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.swiggy.com/",
    "Origin": "https://www.swiggy.com",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
}

ENDPOINTS = {
    # ---- verified working (no auth needed) ----
    "list":      "/dapi/restaurants/list/v5?lat={lat}&lng={lng}&page_type=DESKTOP_WEB_LISTING",
    "landing":   "/dapi/landing/PRE_SEARCH?lat={lat}&lng={lng}",
    "suggest":   "/dapi/restaurants/search/suggest?lat={lat}&lng={lng}&str={q}&trackingId=undefined",
    "search":    "/dapi/restaurants/search/v3?lat={lat}&lng={lng}&str={q}&submitAction=ENTER&trackingId=undefined",
    "menu":      "/mapi/menu/pl?page-type=REGULAR_MENU&complete-menu=true&lat={lat}&lng={lng}&restaurantId={rid}&submitAction=ENTER",
    # ---- auth/session required (capture via swiggy_capture.py) ----
    "cart":      "/dapi/cart",
    "address":   "/dapi/address/v2/list",
    "profile":   "/dapi/user/profile",
}

DEVICE_ID = str(uuid.uuid4())


def headers(extra: dict | None = None) -> dict:
    h = dict(HEADERS)
    h["deviceId"] = DEVICE_ID
    if extra:
        h.update(extra)
    return h


async def _get(session: aiohttp.ClientSession, path: str, params: dict | None = None,
               cookies: dict | None = None) -> dict:
    url = BASE + path
    for attempt in range(3):
        try:
            async with session.get(url, params=params, headers=headers(), cookies=cookies,
                                   timeout=aiohttp.ClientTimeout(total=25)) as r:
                txt = await r.text()
                if r.status != 200:
                    raise RuntimeError(f"HTTP {r.status} {url}")
                return json.loads(txt)
        except Exception as e:
            if attempt == 2:
                raise
            await asyncio.sleep(1.2 * (attempt + 1) + random.random())
    raise RuntimeError("unreachable")


async def get_json(session, path: str, params=None, cookies=None) -> dict:
    return await _get(session, path, params=params, cookies=cookies)


def find_restaurants(obj, out=None):
    """Pull out any dict that looks like a restaurant card."""
    if out is None:
        out = []
    if isinstance(obj, dict):
        if obj.get("name") and obj.get("id") and ("cloudinaryImageId" in obj or "cuisines" in obj):
            out.append({k: obj.get(k) for k in
                        ("id", "name", "cuisines", "avgRating", "deliveryTime",
                         "costForTwo", "cloudinaryImageId", "areaName", "availability")})
        for v in obj.values():
            find_restaurants(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_restaurants(v, out)
    return out


def dedupe(items, key="id"):
    seen, res = set(), []
    for it in items:
        k = it.get(key)
        if k and k not in seen:
            seen.add(k)
            res.append(it)
    return res


async def cmd_list(args):
    async with aiohttp.ClientSession(trust_env=True) as s:
        d = await _get(s, ENDPOINTS["list"].format(lat=args.lat, lng=args.lng))
    rests = dedupe(find_restaurants(d))
    if args.json:
        print(json.dumps(rests, indent=2, ensure_ascii=False))
    else:
        print(f"restaurants found: {len(rests)}")
        for r in rests[:args.limit]:
            print(f"  {r['id']:>8}  {r['name'][:32]:<32} {r.get('avgRating')}★  {r.get('areaName','')}")
    return rests


async def cmd_search(args):
    q = "+".join(args.query.split())
    async with aiohttp.ClientSession(trust_env=True) as s:
        d = await _get(s, ENDPOINTS["search"].format(lat=args.lat, lng=args.lng, q=q))
    rests = dedupe(find_restaurants(d))
    if args.json:
        print(json.dumps({"restaurants": rests, "raw_keys": list(d.get("data", {}).keys())}, indent=2, ensure_ascii=False))
    else:
        print(f"search '{args.query}' -> restaurants: {len(rests)}")
        for r in rests[:args.limit]:
            print(f"  {r['id']:>8}  {r['name'][:32]:<32} {r.get('avgRating')}★")
    return rests


async def cmd_suggest(args):
    q = "+".join(args.query.split())
    async with aiohttp.ClientSession(trust_env=True) as s:
        d = await _get(s, ENDPOINTS["suggest"].format(lat=args.lat, lng=args.lng, q=q))
    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False)[:5000])
    else:
        print(json.dumps(d.get("data", {}), ensure_ascii=False)[:2000])


async def cmd_landing(args):
    async with aiohttp.ClientSession(trust_env=True) as s:
        d = await _get(s, ENDPOINTS["landing"].format(lat=args.lat, lng=args.lng))
    print(json.dumps(d, ensure_ascii=False)[:2000])



def find_menu_items(obj, out=None):
    """Walk menu JSON and pull out dishes with name + price."""
    if out is None:
        out = []
    if isinstance(obj, dict):
        if obj.get("name") and (obj.get("price") is not None or "isVeg" in obj or "category" in obj):
            if obj.get("price") is not None:
                out.append({
                    "id": obj.get("id"),
                    "name": obj.get("name"),
                    "price": (obj.get("price") or 0) / 100,
                    "isVeg": obj.get("isVeg"),
                    "category": obj.get("category"),
                    "description": (obj.get("description") or "")[:120],
                    "image": obj.get("imageId"),
                    "inStock": obj.get("inStock"),
                    "rating": obj.get("ratings", {}).get("aggregatedRating", {}).get("rating")
                              if isinstance(obj.get("ratings"), dict) else None,
                })
        for v in obj.values():
            find_menu_items(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_menu_items(v, out)
    return out


def menu_info(obj, out=None):
    """Restaurant header info + categories from menu JSON."""
    info = {"restaurant": {}, "categories": []}
    def walk(o):
        if isinstance(o, dict):
            if o.get("name") and o.get("cuisines") and not info["restaurant"]:
                info["restaurant"] = {
                    "id": o.get("id"), "name": o.get("name"),
                    "cuisines": [c.get("name") if isinstance(c, dict) else c for c in o.get("cuisines", [])],
                    "avgRating": o.get("avgRating"), "areaName": o.get("areaName"),
                    "costForTwo": o.get("costForTwo"), "availability": o.get("availability"),
                }
            if o.get("title") and (o.get("itemCards") or o.get("categories")):
                info["categories"].append(o.get("title"))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(obj)
    info["categories"] = list(dict.fromkeys(info["categories"]))
    return info


async def cmd_menu(args):
    async with aiohttp.ClientSession(trust_env=True) as s:
        d = await _get(s, ENDPOINTS["menu"].format(lat=args.lat, lng=args.lng, rid=args.rid))
    items = find_menu_items(d)
    seen, uniq = set(), []
    for it in items:
        k = (it["id"] or it["name"])
        if k not in seen:
            seen.add(k); uniq.append(it)
    info = menu_info(d)
    if args.json:
        print(json.dumps({"info": info, "items": uniq}, indent=2, ensure_ascii=False))
    else:
        r = info["restaurant"]
        print(f"{r.get('name')}  ({r.get('areaName')})  {r.get('avgRating')}★  cuisines: {', '.join(map(str,r.get('cuisines',[])))}")
        print(f"categories ({len(info['categories'])}): {', '.join(map(str, info['categories'][:12]))}")
        print(f"dishes: {len(uniq)}")
        for it in uniq[:args.limit]:
            print(f"  ₹{it['price']:<7} {'V' if it['isVeg'] else 'N'}  {it['name'][:44]:<44} {it.get('rating') or ''}")
    return uniq


def main():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--lat", default="12.9351929")
    common.add_argument("--lng", default="77.6244807")
    common.add_argument("--json", action="store_true")
    common.add_argument("--limit", type=int, default=15)

    ap = argparse.ArgumentParser(parents=[common])
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", parents=[common])
    p = sub.add_parser("search", parents=[common]); p.add_argument("query")
    p = sub.add_parser("suggest", parents=[common]); p.add_argument("query")
    sub.add_parser("landing", parents=[common])
    p = sub.add_parser("menu", parents=[common]); p.add_argument("rid")

    args = ap.parse_args()
    fn = {"list": cmd_list, "search": cmd_search, "menu": cmd_menu,
          "suggest": cmd_suggest, "landing": cmd_landing}[args.cmd]
    asyncio.run(fn(args))


if __name__ == "__main__":
    main()