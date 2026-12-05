"""Webhook URL validation with conservative SSRF protections."""
import ipaddress
import os
from urllib.parse import urlparse


def validate_webhook_url(url: str) -> str:
    """Require HTTPS and block private, local, link-local, or non-allowlisted hosts."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("webhook URL must use HTTPS and include a hostname")
    host = parsed.hostname.lower().rstrip(".")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address and (not address.is_global or address.is_multicast):
        raise ValueError("webhook host must be a public address")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise ValueError("local webhook hosts are blocked")
    hosts = os.getenv("KINTSUGI_WEBHOOK_ALLOWLIST", "").split(",")
    allowlist = {item.strip().lower() for item in hosts if item.strip()}
    if allowlist and host not in allowlist:
        raise ValueError("webhook host is not allowlisted")
    return url
