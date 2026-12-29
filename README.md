# Lakwa

Swiggy API integration utilities.

## Install

```bash
python -m pip install -r requirements.txt
```

## Quick start

```python
from swiggy_api import SwiggyAPI

# Example coordinates only; replace with the target delivery area.
api = SwiggyAPI(lat=12.9352, lng=77.6245)

restaurants = api.restaurants()
results = api.search("biryani")
suggestions = api.suggestions("pizza")
landing = api.landing()
menu = api.menu("375041")
```

## Available methods

- `restaurants(offset=None)` — listing; pass `pageOffset.nextOffset` as offset for pagination.
- `menu(restaurant_id)` — full menu through the working `/mapi/menu/pl` endpoint.
- `search(query)` — restaurant search.
- `suggestions(query)` — autocomplete.
- `landing()` — pre-search landing data.
- `instamart_home()` — Instamart home endpoint.
- `cart()` and `coupons()` — session-dependent GET requests.

## Logged-in endpoints

For cart/coupons, supply your own logged-in session:

```python
api = SwiggyAPI(
    lat=12.9352,
    lng=77.6245,
    cookies={"sid": "YOUR_SESSION_ID", "tid": "YOUR_TID"},
    usertoken="YOUR_USERTOKEN",
    device_id="YOUR_DEVICE_UUID",
)
```

Never commit real cookies, tokens, phone numbers, or credentials. Use local
environment variables or a private secret store. The client does not perform
OTP login or place orders.

## Known limitations

- Restaurant details path returned 404; details are included in menu responses.
- The older `/dapi/menu/pl` path returned 403; this client uses `/mapi/menu/pl`.
- Address/profile paths returned 404 and are not exposed as working methods.
- Cart/coupon calls require a valid session and may return 403 if it is expired
  or blocked.
- The endpoint map's Instamart probe returned an empty response for its tested
  coordinates.

These are unofficial endpoints and may change without notice. Use responsibly
and respect Swiggy's terms and rate limits.
