"""Swiggy public/session API client for the Lakwa project.

Only documented GET endpoints are implemented. OTP/login and order mutation flows
are intentionally not automated; authenticated methods require a user-provided
session captured from their own Swiggy session.
"""
from __future__ import annotations

from typing import Any, Optional
from urllib.parse import quote

import requests


class SwiggyAPIError(RuntimeError):
    """Raised when Swiggy returns an HTTP error or invalid JSON."""


class SwiggyAPI:
    BASE_URL = "https://www.swiggy.com"

    def __init__(
        self,
        lat: float,
        lng: float,
        *,
        timeout: int = 20,
        session: Optional[requests.Session] = None,
        cookies: Optional[dict[str, str]] = None,
        usertoken: Optional[str] = None,
        device_id: Optional[str] = None,
    ) -> None:
        self.lat = lat
        self.lng = lng
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{self.BASE_URL}/",
            "Origin": self.BASE_URL,
        })
        if cookies:
            self.session.cookies.update(cookies)
        if usertoken:
            self.session.headers["usertoken"] = usertoken
        if device_id:
            self.session.headers["deviceId"] = device_id

    def _get(self, path: str, *, params: Optional[dict[str, Any]] = None,
             authenticated: bool = False) -> Any:
        if authenticated and not (
            self.session.cookies or self.session.headers.get("usertoken")
        ):
            raise ValueError(
                "This endpoint requires your own logged-in Swiggy session "
                "(cookies and, where applicable, usertoken)."
            )
        url = self.BASE_URL + path
        try:
            response = self.session.get(
                url, params=params, timeout=self.timeout
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            raise SwiggyAPIError(
                f"Swiggy request failed (HTTP {status or 'network error'}): {exc}"
            ) from exc
        try:
            return response.json()
        except ValueError as exc:
            raise SwiggyAPIError("Swiggy returned a non-JSON response.") from exc

    def restaurants(self, *, offset: Optional[str] = None) -> Any:
        params = {
            "lat": self.lat,
            "lng": self.lng,
            "page_type": "DESKTOP_WEB_LISTING",
        }
        if offset:
            params["offset"] = offset
        return self._get("/dapi/restaurants/list/v5", params=params)

    def menu(self, restaurant_id: str) -> Any:
        return self._get(
            "/mapi/menu/pl",
            params={
                "page-type": "REGULAR_MENU",
                "complete-menu": "true",
                "lat": self.lat,
                "lng": self.lng,
                "restaurantId": restaurant_id,
                "submitAction": "ENTER",
            },
        )

    def search(self, query: str) -> Any:
        return self._get(
            "/dapi/restaurants/search/v3",
            params={
                "lat": self.lat,
                "lng": self.lng,
                "str": query,
                "submitAction": "ENTER",
                "trackingId": "undefined",
            },
        )

    def suggestions(self, query: str) -> Any:
        return self._get(
            "/dapi/restaurants/search/suggest",
            params={
                "lat": self.lat,
                "lng": self.lng,
                "str": query,
                "trackingId": "undefined",
            },
        )

    def landing(self) -> Any:
        return self._get(
            "/dapi/landing/PRE_SEARCH",
            params={"lat": self.lat, "lng": self.lng},
        )

    def cart(self) -> Any:
        return self._get("/dapi/cart", authenticated=True)

    def coupons(self) -> Any:
        return self._get("/dapi/cart/coupon", authenticated=True)

    def instamart_home(self) -> Any:
        return self._get(
            "/api/instamart/home",
            params={
                "pageType": "EXPLORE",
                "lat": self.lat,
                "lng": self.lng,
            },
        )
