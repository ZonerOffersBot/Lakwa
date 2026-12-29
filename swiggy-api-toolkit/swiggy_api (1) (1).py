"""
Swiggy public (dapi) client - verified endpoints only.
Run: python3 swiggy_api.py list --lat 12.93 --lng 77.62
     python3 swiggy_api.py search biryani --lat 12.93 --lng 77.62
     python3 swiggy_api.py suggest pizza --lat 12.93 --lng 77.62
     python3 swiggy_api.py landing --lat 12.93 --lng 77.62
"""
import argparse, asyncio, json, random, sys, time, uuid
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


# ---------------------------------------------------------------- Instamart
# Instamart (grocery) runs on its own host + its own /api/instamart/* paths.
# Requests carry a `matcher` header the web app generates (see _im_matcher).

IM_BASE = "https://instamart.swiggy.com"
_IM_ALPHA = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

IM_PATHS = {
    "home":         "/api/instamart/home/v2",
    "select_loc":   "/api/instamart/home/select-location/v2",
    "search":       "/api/instamart/search/v2",
    "search_mart":  "/api/instamart/search/mart/v2",
    "suggest":      "/api/instamart/search/suggest-items/v2",
    "category":     "/api/instamart/category-listing/v2",
    "collection":   "/api/instamart/collection/items",
    "item":         "/api/instamart/item/v2/{id}",
    "item_widgets": "/api/instamart/item/v2/{id}/widgets",
    "footer":       "/api/instamart/im-footer",
}


class ImBlocked(RuntimeError):
    """Instamart answered 403 for an endpoint."""


def _im_matcher() -> str:
    """Replicates the web app's `matcher` header: caesar+7(rand5 + ms + rand5)."""
    def r5():
        e = int(round(random.random() * 100000))
        for _ in range(11):
            if e < 10000:
                e *= 10
            if e > 10000:
                return e
        return 99999
    raw = f"{r5()}{int(time.time() * 1000)}{r5()}"
    return "".join(_IM_ALPHA[(_IM_ALPHA.index(c) + 7) % len(_IM_ALPHA)] if c in _IM_ALPHA else c
                   for c in raw)


def im_headers(extra: dict | None = None) -> dict:
    h = {
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Content-Type": "application/json",
        "Referer": "https://instamart.swiggy.com/",
        "Origin": "https://instamart.swiggy.com",
        "x-channel": "instamart-web",
        "x-device-id": DEVICE_ID,
        "matcher": _im_matcher(),
    }
    if extra:
        h.update(extra)
    return h


async def _im(session: aiohttp.ClientSession, method: str, path: str,
              params: dict | None = None, body: dict | None = None):
    """One Instamart API call. Returns parsed JSON (or {} on empty body)."""
    url = IM_BASE + path
    for attempt in range(2):
        async with session.request(method, url, params=params,
                                   json=body if method != "GET" else None,
                                   headers=im_headers(),
                                   timeout=aiohttp.ClientTimeout(total=25)) as r:
            txt = await r.text()
            if r.status == 403:
                raise ImBlocked(f"403 {path}")
            if r.status != 200:
                raise RuntimeError(f"HTTP {r.status} {url}")
            if not txt.strip():
                return {}
            return json.loads(txt)
        await asyncio.sleep(1.0)


async def im_warm(session: aiohttp.ClientSession, lat: str, lng: str):
    """First call sets deviceId/tid/sid/userLocation cookies on the session."""
    return await _im(session, "GET", IM_PATHS["home"],
                     params={"pageType": "EXPLORE", "lat": lat, "lng": lng,
                             "clientId": "INSTAMART-APP"})


def _money(p):
    if isinstance(p, dict):
        try:
            return float(p.get("units", 0)) + float(p.get("nanos", 0)) / 1e9
        except (TypeError, ValueError):
            return None
    return p


def _im_one(v, item=None) -> dict | None:
    """Build one product record from a variation-like dict."""
    if not isinstance(v, dict) or not v.get("displayName"):
        return None
    price = v.get("price") or {}
    offer = _money(price.get("offerPrice")) if isinstance(price, dict) else None
    mrp = _money(price.get("mrp")) if isinstance(price, dict) else None
    img = None
    if isinstance(v.get("imageIds"), list) and v["imageIds"]:
        img = v["imageIds"][0]
    elif isinstance(v.get("images"), list) and v["images"]:
        img = v["images"][0]
    return {
        "skuId": v.get("skuId"),
        "spinId": v.get("spinId"),
        "name": v.get("displayName") or (item or {}).get("displayName"),
        "brand": v.get("brandName") or (item or {}).get("brand"),
        "pack": v.get("quantityDescription"),
        "price": offer,
        "mrp": mrp,
        "unitPrice": price.get("unitLevelPrice") if isinstance(price, dict) else None,
        "image": img,
        "inStock": (v.get("inStock") if v.get("inStock") is not None
                    else (item or {}).get("inStock")),
        "category": v.get("category"),
    }


def im_products(obj, out=None) -> list:
    """Walk any Instamart payload (home / search / category / collection)."""
    if out is None:
        out = []
    if isinstance(obj, dict):
        if "variations" in obj and isinstance(obj["variations"], list):
            for v in obj["variations"]:
                p = _im_one(v, obj)
                if p:
                    out.append(p)
        elif "price" in obj and "displayName" in obj:
            p = _im_one(obj)
            if p:
                out.append(p)
        for v in obj.values():
            im_products(v, out)
    elif isinstance(obj, list):
        for v in obj:
            im_products(v, out)
    return out


def _dedupe_products(items):
    seen, res = set(), []
    for it in items:
        k = it.get("skuId") or it.get("spinId") or it.get("name")
        if k and k not in seen:
            seen.add(k)
            res.append(it)
    return res


def im_banners(obj, out=None) -> list:
    """Pull banner/collection deeplinks out of a home payload."""
    if out is None:
        out = []
    if isinstance(obj, dict):
        link = (obj.get("action") or {}).get("link") if isinstance(obj.get("action"), dict) else None
        if isinstance(link, str) and "swiggy://" in link:
            out.append({"id": obj.get("id"), "link": link,
                        "text": obj.get("altText") or obj.get("text")})
        for v in obj.values():
            im_banners(v, out)
    elif isinstance(obj, list):
        for v in obj:
            im_banners(v, out)
    return out


def _print_products(items, limit):
    print(f"products: {len(items)}")
    for it in items[:limit]:
        p = it.get("price")
        mrp = it.get("mrp")
        price = f"₹{p:g}" if p is not None else "₹?"
        if mrp and p is not None and mrp > p:
            price += f" (MRP ₹{mrp:g})"
        stock = "" if it.get("inStock") in (True, None) else "  [out of stock]"
        print(f"  {price:<20} {str(it.get('pack') or ''):<12} {str(it.get('name'))[:40]:<40} {it.get('brand') or ''}{stock}")


async def cmd_im_home(args):
    async with aiohttp.ClientSession(trust_env=True,
                                     cookie_jar=aiohttp.CookieJar(unsafe=True)) as s:
        d = await im_warm(s, args.lat, args.lng)
    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False)[:20000])
        return
    cards = ((d or {}).get("data") or {}).get("cards") or []
    items = _dedupe_products(im_products(d))
    print(f"instamart home: {len(cards)} widget(s), {len(items)} product(s)")
    for b in im_banners(d)[:12]:
        if b.get("link"):
            print("  link:", b["link"])
    _print_products(items, args.limit)


async def cmd_im_search(args):
    body = {
        "query": args.query,
        "facets": [],
        "sortAttribute": "",
        "search_results_offset": "",
        "page_type": "INSTAMART_SEARCH_PAGE",
        "is_pre_search_tag": False,
    }
    async with aiohttp.ClientSession(trust_env=True,
                                     cookie_jar=aiohttp.CookieJar(unsafe=True)) as s:
        await im_warm(s, args.lat, args.lng)
        d = await _im(s, "POST", IM_PATHS["search"],
                      params={"lat": args.lat, "lng": args.lng}, body=body)
    items = _dedupe_products(im_products(d))
    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False)[:20000])
        return
    print(f"instamart search '{args.query}' -> {len(items)} product(s)")
    _print_products(items, args.limit)


async def cmd_im_suggest(args):
    async with aiohttp.ClientSession(trust_env=True,
                                     cookie_jar=aiohttp.CookieJar(unsafe=True)) as s:
        await im_warm(s, args.lat, args.lng)
        d = await _im(s, "GET", IM_PATHS["suggest"],
                      params={"lat": args.lat, "lng": args.lng, "query": args.query,
                              "page_type": "INSTAMART_AUTO_SUGGEST_PAGE"})
    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False)[:8000])
        return
    print(json.dumps(d, ensure_ascii=False)[:2000])


async def cmd_im_category(args):
    async with aiohttp.ClientSession(trust_env=True,
                                     cookie_jar=aiohttp.CookieJar(unsafe=True)) as s:
        await im_warm(s, args.lat, args.lng)
        d = await _im(s, "GET", IM_PATHS["category"],
                      params={"lat": args.lat, "lng": args.lng,
                              "categoryId": args.cid, "taxonomyType": "L1"})
    items = _dedupe_products(im_products(d))
    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False)[:20000])
        return
    print(f"instamart category {args.cid} -> {len(items)} product(s)")
    _print_products(items, args.limit)


async def cmd_im_collection(args):
    async with aiohttp.ClientSession(trust_env=True,
                                     cookie_jar=aiohttp.CookieJar(unsafe=True)) as s:
        await im_warm(s, args.lat, args.lng)
        d = await _im(s, "GET", IM_PATHS["collection"],
                      params={"lat": args.lat, "lng": args.lng,
                              "collectionId": args.cid})
    items = _dedupe_products(im_products(d))
    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False)[:20000])
        return
    print(f"instamart collection {args.cid} -> {len(items)} product(s)")
    _print_products(items, args.limit)


async def cmd_im_item(args):
    async with aiohttp.ClientSession(trust_env=True,
                                     cookie_jar=aiohttp.CookieJar(unsafe=True)) as s:
        await im_warm(s, args.lat, args.lng)
        d = await _im(s, "GET", IM_PATHS["item"].format(id=args.iid),
                      params={"lat": args.lat, "lng": args.lng})
    if args.json:
        print(json.dumps(d, indent=2, ensure_ascii=False)[:20000])
        return
    items = _dedupe_products(im_products(d))
    print(f"instamart item {args.iid}")
    _print_products(items, args.limit)
    if not items:
        print(json.dumps(d, ensure_ascii=False)[:800])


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

    # ---- instamart ----
    sub.add_parser("im-home", parents=[common])
    p = sub.add_parser("im-search", parents=[common]); p.add_argument("query")
    p = sub.add_parser("im-suggest", parents=[common]); p.add_argument("query")
    p = sub.add_parser("im-category", parents=[common]); p.add_argument("cid")
    p = sub.add_parser("im-collection", parents=[common]); p.add_argument("cid")
    p = sub.add_parser("im-item", parents=[common]); p.add_argument("iid")

    args = ap.parse_args()
    fn = {"list": cmd_list, "search": cmd_search, "menu": cmd_menu,
          "suggest": cmd_suggest, "landing": cmd_landing,
          "im-home": cmd_im_home, "im-search": cmd_im_search,
          "im-suggest": cmd_im_suggest, "im-category": cmd_im_category,
          "im-collection": cmd_im_collection, "im-item": cmd_im_item}[args.cmd]
    try:
        asyncio.run(fn(args))
    except ImBlocked as e:
        print(f"blocked: {e}\n"
              "Instamart answers 403 to these content paths from this IP "
              "(datacenter / outside India). The request shape is right - "
              "run it from an Indian / residential IP.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()