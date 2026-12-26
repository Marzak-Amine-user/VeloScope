"""Compile a portable single-page offline demo from the real snapshot."""

import json
from pathlib import Path

from app.store import read
from app.report import save_report


def build():
    html = Path("web/index.html").read_text(encoding="utf8")
    archive = read()
    save_report(archive)
    data = json.dumps(archive, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    html = html.replace(
        '<link rel="stylesheet" href="style.css" />',
        "<style>" + Path("web/style.css").read_text(encoding="utf8") + "</style>",
    )
    html = html.replace(
        '<script src="map.js"></script>',
        "<script>window.offline="
        + data
        + ";"
        + Path("web/map.js").read_text()
        + "</script>",
    )
    html = html.replace(
        '<script src="ui.js"></script>',
        "<script>" + Path("web/ui.js").read_text(encoding="utf8") + "</script>",
    )
    html = html.replace(
        '<script src="analytics.js"></script>',
        "<script>" + Path("web/analytics.js").read_text(encoding="utf8") + "</script>",
    )
    Path("VeloScope.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build()
