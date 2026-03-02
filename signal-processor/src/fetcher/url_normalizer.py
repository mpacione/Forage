from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlencode, urlparse


_AMPPROJECT_PATTERN = re.compile(
    r"^https?://[^/]*cdn\.ampproject\.org/[cv]/(?:s/)?(.+)$"
)

_GOOGLE_BING_AMP_PATTERN = re.compile(
    r"^https?://(?:www\.)?(?:google|bing)\.com/amp/s/(.+)$"
)

_AMP_QUERY_PARAMS = frozenset({"amp_js_v", "usqp", "amp_gsa", "amp_tf"})


def unwrap_amp_cache_url(url: str) -> str:
    match = _AMPPROJECT_PATTERN.match(url)
    if match:
        canonical = match.group(1)
        has_s = "/s/" in url.split("cdn.ampproject.org", 1)[1]
        scheme = "https" if has_s else "http"
        canonical = _strip_amp_query_params(canonical)
        return f"{scheme}://{canonical}"

    match = _GOOGLE_BING_AMP_PATTERN.match(url)
    if match:
        canonical = match.group(1)
        canonical = _strip_amp_query_params(canonical)
        return f"https://{canonical}"

    parsed = urlparse(url)
    if parsed.path.rstrip("/").endswith("/amp"):
        cleaned_path = re.sub(r"/amp/?$", "", parsed.path)
        return parsed._replace(path=cleaned_path).geturl()

    return url


_REDIRECT_RULES: list[tuple[frozenset[str], str | None, list[str]]] = [
    (frozenset({"l.facebook.com", "lm.facebook.com"}), None, ["u"]),
    (frozenset({"slack-redir.net"}), None, ["url"]),
    (frozenset({"out.reddit.com"}), None, ["url"]),
    (frozenset({"safelinks.protection.outlook.com"}), None, ["url"]),
    (frozenset({"www.google.com", "google.com"}), "/url", ["q", "url"]),
    (frozenset({"www.linkedin.com", "linkedin.com"}), "/redir/redirect", ["url"]),
]


def unwrap_redirect_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.hostname or ""

    for hosts, required_path, param_names in _REDIRECT_RULES:
        if host not in hosts:
            continue
        if required_path and not parsed.path.startswith(required_path):
            continue

        query_params = parse_qs(parsed.query)
        for param_name in param_names:
            values = query_params.get(param_name)
            if values:
                return unquote(values[0])

    return url


_TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "msclkid", "dclid", "twclid", "li_fat_id",
    "ref", "ref_src", "ref_url",
    "_ga", "_gl", "mc_cid", "mc_eid",
})


def strip_tracking_params(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.query:
        return url

    params = parse_qs(parsed.query, keep_blank_values=True)
    filtered = {k: v for k, v in params.items() if k not in _TRACKING_PARAMS}

    if not filtered:
        return parsed._replace(query="").geturl()

    cleaned_query = urlencode(filtered, doseq=True)
    return parsed._replace(query=cleaned_query).geturl()


def normalize_signal_url(url: str) -> str:
    result = unwrap_redirect_url(url)
    result = unwrap_amp_cache_url(result)
    result = strip_tracking_params(result)

    parsed = urlparse(result)
    path = parsed.path
    if len(path) > 1 and path.endswith("/"):
        result = parsed._replace(path=path.rstrip("/")).geturl()

    return result


def _strip_amp_query_params(canonical: str) -> str:
    if "?" not in canonical:
        return canonical

    base, query_string = canonical.split("?", 1)
    if "#" in query_string:
        query_string, fragment = query_string.split("#", 1)
    else:
        fragment = None

    params = query_string.split("&")
    kept = [p for p in params if p.split("=", 1)[0] not in _AMP_QUERY_PARAMS]

    if fragment:
        kept = [p for p in kept if p.split("=", 1)[0] != fragment.split("=", 1)[0]]

    if not kept:
        return base

    return f"{base}?{'&'.join(kept)}"
