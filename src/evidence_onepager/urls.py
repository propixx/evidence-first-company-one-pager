from __future__ import annotations

import hashlib
import ipaddress
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


TRACKING_PARAMETERS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "source",
}


def normalize_url(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("URL cannot be empty.")
    if "://" not in value:
        value = f"https://{value}"
    parsed = urlparse(value)
    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if scheme not in {"http", "https"} or not hostname:
        raise ValueError("Only absolute HTTP(S) URLs are supported.")
    port = parsed.port
    netloc = hostname
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{hostname}:{port}"
    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/")
    query = urlencode(
        sorted(
            (key, val)
            for key, val in parse_qsl(parsed.query, keep_blank_values=True)
            if key.lower() not in TRACKING_PARAMETERS and not key.lower().startswith("utm_")
        )
    )
    return urlunparse((scheme, netloc, path, "", query, ""))


def validate_public_url(value: str) -> str:
    normalized = normalize_url(value)
    hostname = urlparse(normalized).hostname or ""
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
        raise ValueError("Local network URLs are not allowed.")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return normalized
    if not address.is_global:
        raise ValueError("Private or non-public IP addresses are not allowed.")
    return normalized


def source_id_for_url(url: str) -> str:
    canonical = normalize_url(url)
    return f"src_{hashlib.sha1(canonical.encode('utf-8')).hexdigest()[:12]}"


def domain_for_url(url: str) -> str:
    return (urlparse(normalize_url(url)).hostname or "").removeprefix("www.")


def same_domain(left: str, right: str) -> bool:
    left_domain = domain_for_url(left)
    right_domain = domain_for_url(right)
    return left_domain == right_domain or left_domain.endswith(f".{right_domain}") or right_domain.endswith(
        f".{left_domain}"
    )

