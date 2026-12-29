# Swiggy API toolkit (verified 2026-12-26)

## Files
- `swiggy_api.py`      - working client for the no-login endpoints
- `swiggy_endpoints.json` - every probed endpoint + status + note
- `swiggy_capture.py`  - mitmproxy addon for login-only endpoints (cart/orders/address/OTP)

## Install
```
pip install aiohttp mitmproxy
```

## Run (no login needed)
```
python3 swiggy_api.py list   --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py search biryani --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py suggest pizza  --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py menu 375041    --lat 12.9351929 --lng 77.6244807
python3 swiggy_api.py landing --lat 12.9351929 --lng 77.6244807
```
Add `--json` for raw JSON output.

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