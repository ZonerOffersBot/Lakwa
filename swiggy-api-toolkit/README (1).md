# Swiggy API toolkit (verified 2026-12-26)

Food (www.swiggy.com) + Instamart grocery (instamart.swiggy.com).

## Files
- `swiggy_api.py`         - working client for the no-login endpoints (food + instamart)
- `swiggy_endpoints.json` - every probed endpoint + status + note
- `swiggy_capture.py`     - mitmproxy addon for login-only endpoints (cart/orders/address/OTP)

## Install
```
pip install aiohttp mitmproxy
```

## Run — food (no login)
```
python3 swiggy_api.py list   --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py search biryani --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py suggest pizza  --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py menu 375041    --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py landing --lat 12.9351929 --lng 77.6244807
```

## Run — Instamart (grocery)
```
python3 swiggy_api.py im-home                --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py im-search milk         --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py im-suggest milk        --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py im-category <categoryId>
python3 swiggy_api.py im-collection <collectionId>
python3 swiggy_api.py im-item <spinId|skuId>
```
Add `--json` for raw JSON output (truncated at 20k chars).
`im-home` prints the collection deeplinks (`swiggy://stores/instamart/collection-listing?collectionId=...`)
and the product carousel parsed out of the home widgets.

### Instamart notes
- Base: `https://instamart.swiggy.com`, paths under `/api/instamart/*` (NOT the food `dapi/mapi` paths).
- Every request needs header `matcher` = caesar(+7) of `rand5 + Date.now() + rand5` over
  `a-zA-Z0-9` — `swiggy_api.py` generates it automatically (`_im_matcher`).
- `home/v2` also sets `deviceId / tid / sid / platform=web / subplatform=pwa / userLocation`
  cookies — the client keeps one cookie jar and warms up on `home/v2` before other calls.
- `home/v2` works from a datacenter/non-India IP (~105KB); `search / category / collection / item`
  answer 403 (CloudFront error page) from this IP. Shape of the request is the same as the web
  app sends (see `swiggy_endpoints.json` -> `instamart_endpoints`). Run those from an Indian or
  residential IP.
- Product price format: `price = {mrp:{units:"60",nanos:0}, offerPrice:{units:"48",nanos:0}, unitLevelPrice:"9.6/100 g"}`.
  `swiggy_api.py` converts to rupees.

## Capture login endpoints
```
mitmweb -s swiggy_capture.py        # web UI on :8081
# or
mitmdump -s swiggy_capture.py
```
1. Phone Wi-Fi proxy -> `<pc-ip>:8080`
2. Open http://mitm.it on phone -> install cert (Android 7+ needs user cert / or use web Swiggy in Chrome)
3. Open Swiggy -> login -> browse -> cart -> place order
4. Check `swiggy_api.log` + `swiggy_captured/` (JSON responses + `.req.json` replay descriptors)

## Notes
- `dapi/restaurants/list/v5` pagination: pass `&offset=<data.pageOffset.nextOffset>`
- `dapi/menu/pl` = 403, `mapi/menu/pl` = 200 (same params)
- OTP endpoint: don't spam - Swiggy rate-limits per number/device
- Swiggy rotates paths (v2->v3->v5). If one 404s, capture fresh from app traffic.