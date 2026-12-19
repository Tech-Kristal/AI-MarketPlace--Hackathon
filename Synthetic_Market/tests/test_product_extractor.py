import pytest

from services.product_extractor import parse_product_html, validate_url


def test_validate_url_accepts_https():
    assert validate_url("https://example.com/product") == "https://example.com/product"


def test_validate_url_rejects_bad_schemes():
    with pytest.raises(ValueError):
        validate_url("file:///etc/passwd")
    with pytest.raises(ValueError):
        validate_url("ftp://example.com/item")
    with pytest.raises(ValueError):
        validate_url("")


def test_parse_jsonld_product():
    html = """
    <html><head>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org/",
      "@type": "Product",
      "name": "AeroFit Bottle",
      "description": "Insulated stainless bottle",
      "brand": {"@type": "Brand", "name": "Aero"},
      "category": "Outdoors",
      "material": "Stainless Steel",
      "image": ["https://example.com/img/bottle.jpg"],
      "offers": {"@type": "Offer", "price": "34.99", "priceCurrency": "USD"}
    }
    </script>
    </head><body><h1>AeroFit</h1></body></html>
    """
    res = parse_product_html(html, "https://example.com/p/bottle")
    assert res.ok is True
    assert res.fields["name"] == "AeroFit Bottle"
    assert res.fields["price"] == 34.99
    assert res.fields["currency"] == "USD"
    assert res.fields["brand"] == "Aero"
    assert res.fields["material"] == "Stainless Steel"
    assert res.image_url == "https://example.com/img/bottle.jpg"
    assert all(src == "webpage" for src in res.field_sources.values())


def test_parse_opengraph_fallback():
    html = """
    <html><head>
      <meta property="og:title" content="NoiseCanceler Z" />
      <meta property="og:description" content="Over-ear wireless headphones" />
      <meta property="og:image" content="/assets/z.png" />
      <meta property="product:price:amount" content="129.50" />
      <meta property="product:price:currency" content="EUR" />
    </head><body></body></html>
    """
    res = parse_product_html(html, "https://shop.example.org/item/z")
    assert res.ok is True
    assert res.fields["name"] == "NoiseCanceler Z"
    assert res.fields["price"] == 129.5
    assert res.fields["currency"] == "EUR"
    assert res.image_url == "https://shop.example.org/assets/z.png"


def test_detects_blocked_and_captcha_pages():
    res_403 = parse_product_html("<html><title>Forbidden</title></html>", "https://example.com", status_code=403)
    assert res_403.ok is False
    assert "403" in res_403.error

    res_captcha = parse_product_html(
        "<html><title>Attention Required! | Cloudflare</title><body>Please verify you are human (CAPTCHA)</body></html>",
        "https://example.com",
        status_code=200,
    )
    assert res_captcha.ok is False
    assert "never bypasses" in res_captcha.error.lower()


def test_no_metadata_fails_gracefully():
    res = parse_product_html("<html><body><p>Hello world</p></body></html>", "https://example.com")
    assert res.ok is False
    assert "manual" in res.error.lower()
