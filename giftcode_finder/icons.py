"""Serve every picture from the site itself.

The data points at pictures on other hosts (Community Dragon for TFT, the
Fandom wiki and the ZigZaGame forum for Neo Monsters...). Some readers'
browsers or networks cannot load those hosts at all, and then the page shows
no icon anywhere. So when the site is built, each picture is downloaded once,
shrunk to a small WebP and written next to the page; the site's JSON files then
point at ``icons/<hash>.webp``. A picture that cannot be fetched keeps its
original address. Downloaded pictures are kept in a cache folder between runs.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

HOSTS = {
    "raw.communitydragon.org",
    "ddragon.leagueoflegends.com",
    "neo-monsters-warroom.pages.dev",
    "static.wikia.nocookie.net",
    "us1.discourse-cdn.com",
    "cdn.dak.gg",
    "lolchess.gg",
}
IMAGE = re.compile(r"\.(?:png|jpe?g|webp|gif)(?:[?#]|$)|/scale-to-width", re.I)
SIZE = 96  # px, the largest an icon is shown (at 2x for a 48px avatar)
USER_AGENT = "GiftCodeFinder-bot/1.0"


def is_icon(value: str) -> bool:
    return value.startswith("https://") and urlparse(value).netloc in HOSTS and bool(IMAGE.search(value))


def _key(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:20]


def _walk(value, found: set) -> None:
    if isinstance(value, dict):
        for item in value.values():
            _walk(item, found)
    elif isinstance(value, list):
        for item in value:
            _walk(item, found)
    elif isinstance(value, str) and is_icon(value):
        found.add(value)


def _replace(value, mapping: dict):
    if isinstance(value, dict):
        return {k: _replace(v, mapping) for k, v in value.items()}
    if isinstance(value, list):
        return [_replace(v, mapping) for v in value]
    if isinstance(value, str):
        return mapping.get(value, value)
    return value


def shrink(data: bytes, size: int = SIZE) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        image.load()
        image = image.convert("RGBA")
        image.thumbnail((size, size), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "WEBP", quality=82, method=4)
        return out.getvalue()


def _download(url: str, cache: Path, get) -> bool:
    path = cache / f"{_key(url)}.webp"
    if path.exists():
        return True
    try:
        data = get(url)
        small = shrink(data)
    except Exception:
        return False
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(small)
    tmp.replace(path)
    return True


def _requests_get(timeout: float = 20.0):
    import requests

    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    adapter = requests.adapters.HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=1)
    session.mount("https://", adapter)

    def get(url: str) -> bytes:
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        return response.content

    return get


def localize(site_dir: str | Path, cache_dir: str | Path, get=None, workers: int = 16, log=print) -> dict:
    """Point the site's JSON files at local copies of their pictures.
    Returns counts: {"icons": found, "local": served from the site, "failed": kept remote}."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        log("  ảnh: thiếu thư viện Pillow, giữ địa chỉ ảnh gốc")
        return {"icons": 0, "local": 0, "failed": 0}
    site_dir, cache = Path(site_dir), Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    files = {}
    found: set[str] = set()
    for path in sorted(site_dir.glob("*.json")):
        try:
            files[path] = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        _walk(files[path], found)
    index = site_dir / "index.html"
    html = index.read_text(encoding="utf-8") if index.exists() else ""
    found.update(u for u in re.findall(r'https://[^"\'\s<>\\]+', html) if is_icon(u))
    urls = sorted(found)
    get = get or _requests_get()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        ok = dict(zip(urls, pool.map(lambda u: _download(u, cache, get), urls)))
    out = site_dir / "icons"
    out.mkdir(exist_ok=True)
    mapping = {}
    for url in urls:
        if ok[url]:
            name = f"{_key(url)}.webp"
            shutil.copyfile(cache / name, out / name)
            mapping[url] = f"icons/{name}"
    for path, data in files.items():
        new = _replace(data, mapping)
        if new != data:
            indent = 2 if path.read_text(encoding="utf-8").startswith("{\n") else None
            separators = None if indent else (",", ":")
            path.write_text(json.dumps(new, ensure_ascii=False, indent=indent, separators=separators) + "\n", encoding="utf-8")
    if html:
        new_html = html
        for url in sorted(mapping, key=len, reverse=True):
            new_html = new_html.replace(url, mapping[url])
        if new_html != html:
            index.write_text(new_html, encoding="utf-8")
    failed = len(urls) - len(mapping)
    log(f"  ảnh: {len(mapping)}/{len(urls)} phục vụ từ trang{f', {failed} giữ địa chỉ gốc' if failed else ''}")
    return {"icons": len(urls), "local": len(mapping), "failed": failed}
