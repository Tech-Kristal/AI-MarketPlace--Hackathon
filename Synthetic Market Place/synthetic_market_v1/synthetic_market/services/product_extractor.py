from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

DEFAULT_TIMEOUT_S = 12
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB safety cap
MAX_HTML_BYTES = 4 * 1024 * 1024    # 4 MB safety cap

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; SyntheticMarketBot/1.0; "
        "public metadata extraction for research)"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.8",
}

_BLOCK_INDICATORS = (
    "captcha",
    "verify you are human",
    "are you a robot",
    "cf-challenge",
    "attention required! | cloudflare",
    "access denied",
    "bot detection",
    "pardon our interruption",
    "enable javascript and cookies to continue",
)


@dataclass
class ExtractionResult:
    source_url: str
    ok: bool
    fields: dict[str, Any] = field(default_factory=dict)
    field_sources: dict[str, str] = field(default_factory=dict)
    image_url: str = ""
    warnings: list[str] = field(default_factory=list)
    error: str = ""


def validate_url(url: str) -> str:
    """Validate and normalize a public HTTP(S) URL."""
    cleaned = url.strip()
    if not cleaned:
        raise ValueError("URL cannot be empty.")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http:// and https:// URLs are supported.")
    if not parsed.netloc or "." not in parsed.netloc and parsed.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError(f"Invalid URL host: {parsed.netloc!r}")
    return cleaned


def _detect_blocked_page(status_code: int, title: str, text_snippet: str) -> str | None:
    if status_code in (401, 403):
        return (
            f"Access restricted by the website (HTTP {status_code}). "
            "Login-protected or blocked pages cannot be extracted automatically. "
            "Please enter product details manually."
        )
    if status_code == 429:
        return (
            "The website rate-limited the request (HTTP 429). "
            "Please try again later or enter product details manually."
        )
    combined = f"{title}\n{text_snippet}".lower()
    for indicator in _BLOCK_INDICATORS:
        if indicator in combined:
            return (
                "The page appears to be protected by anti-bot verification or a CAPTCHA. "
                "Synthetic Market never bypasses protections. Please enter product details manually."
            )
    return None


def _parse_price(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    text = str(value).strip().replace(",", "")
    match = re.search(r"(\d+(?:\.\d{1,2})?)", text)
    if match:
        try:
            num = float(match.group(1))
            return num if num > 0 else None
        except ValueError:
            return None
    return None


def _normalize_currency(value: Any) -> str:
    if not value:
        return ""
    text = str(value).strip().upper()
    symbol_map = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR"}
    if text in symbol_map:
        return symbol_map[text]
    if re.fullmatch(r"[A-Z]{3}", text):
        return text
    return ""


def _find_product_jsonld(node: Any) -> dict[str, Any] | None:
    """Recursively locate a schema.org Product object inside JSON-LD data."""
    if isinstance(node, list):
        for item in node:
            found = _find_product_jsonld(item)
            if found:
                return found
        return None
    if isinstance(node, dict):
        node_type = node.get("@type", "")
        types = [node_type] if isinstance(node_type, str) else list(node_type or [])
        if any(str(t).lower() == "product" for t in types):
            return node
        if "@graph" in node:
            return _find_product_jsonld(node["@graph"])
    return None


def _extract_from_jsonld(soup: BeautifulSoup) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for script in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.I)}):
        raw = script.string or script.get_text() or ""
        raw = raw.strip()
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue
        product = _find_product_jsonld(parsed)
        if not product:
            continue

        if product.get("name"):
            out.setdefault("name", str(product["name"]).strip())
        if product.get("description"):
            out.setdefault("description", str(product["description"]).strip())
        if product.get("category"):
            cat = product["category"]
            out.setdefault("category", str(cat).strip() if not isinstance(cat, list) else str(cat[0]).strip())
        brand = product.get("brand")
        if isinstance(brand, dict) and brand.get("name"):
            out.setdefault("brand", str(brand["name"]).strip())
        elif isinstance(brand, str) and brand.strip():
            out.setdefault("brand", brand.strip())
        if product.get("material"):
            out.setdefault("material", str(product["material"]).strip())

        image = product.get("image")
        if isinstance(image, list) and image:
            image = image[0]
        if isinstance(image, dict):
            image = image.get("url")
        if isinstance(image, str) and image.strip():
            out.setdefault("image_url", image.strip())

        offers = product.get("offers")
        if isinstance(offers, list) and offers:
            offers = offers[0]
        if isinstance(offers, dict):
            price = _parse_price(offers.get("price") or offers.get("lowPrice"))
            if price is not None:
                out.setdefault("price", price)
            currency = _normalize_currency(offers.get("priceCurrency"))
            if currency:
                out.setdefault("currency", currency)
        break
    return out


def _meta_content(soup: BeautifulSoup, *keys: str) -> str:
    for key in keys:
        tag = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if tag and tag.get("content"):
            val = str(tag["content"]).strip()
            if val:
                return val
    return ""


def _extract_from_opengraph(soup: BeautifulSoup) -> dict[str, Any]:
    out: dict[str, Any] = {}
    title = _meta_content(soup, "og:title", "twitter:title")
    if title:
        out["name"] = title
    desc = _meta_content(soup, "og:description", "twitter:description", "description")
    if desc:
        out["description"] = desc
    img = _meta_content(soup, "og:image", "og:image:secure_url", "twitter:image")
    if img:
        out["image_url"] = img
    price = _parse_price(_meta_content(soup, "product:price:amount", "og:price:amount"))
    if price is not None:
        out["price"] = price
    currency = _normalize_currency(_meta_content(soup, "product:price:currency", "og:price:currency"))
    if currency:
        out["currency"] = currency
    brand = _meta_content(soup, "product:brand", "og:brand")
    if brand:
        out["brand"] = brand
    return out


def parse_product_html(html: str, source_url: str, status_code: int = 200) -> ExtractionResult:
    """Parse HTML string into an ExtractionResult (pure function, easy to unit-test)."""
    soup = BeautifulSoup(html, "html.parser")
    title_text = soup.title.get_text(" ", strip=True) if soup.title else ""
    body_snippet = soup.get_text(" ", strip=True)[:2500]

    blocked = _detect_blocked_page(status_code, title_text, body_snippet)
    if blocked:
        return ExtractionResult(source_url=source_url, ok=False, error=blocked)

    jsonld = _extract_from_jsonld(soup)
    og = _extract_from_opengraph(soup)

    merged: dict[str, Any] = {}
    sources: dict[str, str] = {}
    warnings: list[str] = []

    for key in ("name", "description", "category", "brand", "material", "price", "currency"):
        val = jsonld.get(key) if jsonld.get(key) not in (None, "") else og.get(key)
        if val not in (None, ""):
            merged[key] = val
            sources[key] = "webpage"

    if "name" not in merged and title_text:
        merged["name"] = title_text
        sources["name"] = "webpage"
        warnings.append("Product name was inferred from the page <title>; please verify it.")

    raw_img = jsonld.get("image_url") or og.get("image_url") or ""
    image_url = urljoin(source_url, raw_img) if raw_img else ""

    if not merged and not image_url:
        return ExtractionResult(
            source_url=source_url,
            ok=False,
            error=(
                "No structured product metadata (JSON-LD or Open Graph) was found on this page. "
                "Please enter product details manually."
            ),
        )

    if "price" not in merged:
        warnings.append("Price could not be extracted from the page; please enter it before saving.")
    if "currency" not in merged:
        warnings.append("Currency was not specified on the page.")
    if not image_url:
        warnings.append("No product image URL was found on the page.")

    return ExtractionResult(
        source_url=source_url,
        ok=True,
        fields=merged,
        field_sources=sources,
        image_url=image_url,
        warnings=warnings,
    )


def extract_product_from_url(url: str, timeout_s: int = DEFAULT_TIMEOUT_S) -> ExtractionResult:
    """Fetch a public webpage and extract available product metadata."""
    try:
        clean_url = validate_url(url)
    except ValueError as exc:
        return ExtractionResult(source_url=url, ok=False, error=str(exc))

    try:
        resp = requests.get(clean_url, headers=_HEADERS, timeout=timeout_s, allow_redirects=True)
    except requests.exceptions.SSLError:
        return ExtractionResult(
            source_url=clean_url,
            ok=False,
            error="SSL certificate verification failed for this URL.",
        )
    except requests.exceptions.Timeout:
        return ExtractionResult(
            source_url=clean_url,
            ok=False,
            error=f"Request timed out after {timeout_s} seconds.",
        )
    except requests.exceptions.ConnectionError:
        return ExtractionResult(
            source_url=clean_url,
            ok=False,
            error="Could not connect to the website. Check your internet connection and URL.",
        )
    except requests.RequestException as exc:
        return ExtractionResult(
            source_url=clean_url,
            ok=False,
            error=f"Failed to fetch URL: {exc}",
        )

    if resp.status_code in (401, 403, 429):
        blocked = _detect_blocked_page(resp.status_code, "", "")
        return ExtractionResult(source_url=clean_url, ok=False, error=blocked or f"HTTP {resp.status_code}")

    if resp.status_code >= 400:
        return ExtractionResult(
            source_url=clean_url,
            ok=False,
            error=f"The website returned HTTP {resp.status_code}. Please verify the URL.",
        )

    content_type = resp.headers.get("Content-Type", "").lower()
    if "html" not in content_type and "xml" not in content_type:
        return ExtractionResult(
            source_url=clean_url,
            ok=False,
            error=f"URL did not return an HTML webpage (Content-Type: {content_type or 'unknown'}).",
        )

    html = resp.text[:MAX_HTML_BYTES]
    return parse_product_html(html, source_url=resp.url or clean_url, status_code=resp.status_code)


def download_image_bytes(image_url: str, timeout_s: int = DEFAULT_TIMEOUT_S) -> tuple[bytes, str] | None:
    """Download preview image bytes safely. Returns (bytes, extension) or None."""
    try:
        clean_url = validate_url(image_url)
        resp = requests.get(clean_url, headers=_HEADERS, timeout=timeout_s, stream=True)
        if resp.status_code != 200:
            return None
        ctype = resp.headers.get("Content-Type", "").lower()
        if not ctype.startswith("image/"):
            return None
        chunks = []
        total = 0
        for chunk in resp.iter_content(chunk_size=65536):
            total += len(chunk)
            if total > MAX_IMAGE_BYTES:
                return None
            chunks.append(chunk)
        raw = b"".join(chunks)
        ext_map = {
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/webp": ".webp",
        }
        ext = ext_map.get(ctype.split(";")[0].strip(), ".jpg")
        return raw, ext
    except Exception:
        return None
