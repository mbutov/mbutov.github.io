"""Дата изменения страниц в sitemap.xml собранного сайта и список изменившихся адресов.

Аргументы: каталог репозитория сайта, каталог репозитория cv, каталог собранного сайта.
lastmod - время последнего коммита исходника страницы: /cv/NAME.html - NAME.md в cv,
остальные - файл сайта (index.html для адресов на /).
Изменившиеся адреса - с lastmod, не совпадающим с опубликованной картой сайта;
печатаются JSON-списком для IndexNow.
"""
import json
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SITE_URL = "https://mbutov.github.io/"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def source_of(url: str, site: Path, cv: Path) -> tuple[Path, str]:
    path = url.removeprefix(SITE_URL)
    if path.startswith("cv/") and path.endswith(".html"):
        return cv, path.removeprefix("cv/").removesuffix(".html") + ".md"
    return site, path + "index.html" if path == "" or path.endswith("/") else path


def last_commit(repo: Path, file: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%cI", "--", file],
                         capture_output=True, text=True, check=True).stdout.strip()
    if not out:
        raise SystemExit(f"нет истории git для {repo / file}")
    return out


def published_lastmod() -> dict[str, str]:
    try:
        with urllib.request.urlopen(SITE_URL + "sitemap.xml", timeout=20) as response:
            root = ET.fromstring(response.read())
    except Exception as e:  # нет опубликованной карты - считать изменившимся всё
        print(f"опубликованная карта сайта недоступна: {e}", file=sys.stderr)
        return {}
    return {u.findtext("sm:loc", namespaces=NS): u.findtext("sm:lastmod", namespaces=NS)
            for u in root.findall("sm:url", NS)}


def main() -> None:
    site, cv, out = (Path(a) for a in sys.argv[1:4])
    sitemap = out / "sitemap.xml"
    text = sitemap.read_text(encoding="utf-8")
    published = published_lastmod()
    changed = []

    def add_lastmod(m: re.Match) -> str:
        indent, url = m.group(1), m.group(2)
        lastmod = last_commit(*source_of(url, site, cv))
        if published.get(url) != lastmod:
            changed.append(url)
        return f"{m.group(0)}\n{indent}<lastmod>{lastmod}</lastmod>"

    text = re.sub(r"^( *)<loc>([^<]+)</loc>", add_lastmod, text, flags=re.M)
    sitemap.write_text(text, encoding="utf-8")
    print(json.dumps(changed))


if __name__ == "__main__":
    main()
