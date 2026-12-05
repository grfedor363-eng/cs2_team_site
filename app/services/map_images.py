from pathlib import Path

import requests

RADAR_BASE = "https://raw.githubusercontent.com/MurkyYT/cs2-map-icons/main/images/radars"
RADARS = {
    "mirage": "de_mirage_radar_psd.png",
    "inferno": "de_inferno_radar_psd.png",
    "nuke": "de_nuke_radar_psd.png",
    "nuke_lower": "de_nuke_lower_radar_psd.png",
    "ancient": "de_ancient_radar_psd.png",
    "anubis": "de_anubis_radar_psd.png",
    "dust2": "de_dust2_radar_psd.png",
    "train": "de_train_radar_psd.png",
}

SVG_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <rect width="1024" height="1024" fill="#151b26"/>
  <g stroke="#263244" stroke-width="2">
    {grid}
  </g>
  <circle cx="512" cy="512" r="330" fill="none" stroke="#2b3a50" stroke-width="4" stroke-dasharray="14 10"/>
  <text x="512" y="490" text-anchor="middle" fill="#64748b" font-family="Arial, sans-serif" font-size="72" font-weight="bold">{name}</text>
  <text x="512" y="560" text-anchor="middle" fill="#475569" font-family="Arial, sans-serif" font-size="30">радар недоступен · загрузите подложку в админке</text>
</svg>
"""


def download_radar(slug, folder, timeout=15):
    filename = RADARS.get(slug)
    if not filename:
        return None
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        response = requests.get(f"{RADAR_BASE}/{filename}", timeout=timeout)
        response.raise_for_status()
        if not response.content.startswith(b"\x89PNG"):
            return None
    except requests.RequestException:
        return None
    target = folder / f"{slug}.png"
    target.write_bytes(response.content)
    return f"maps/{slug}.png"


def ensure_map_image(slug, name, folder):
    downloaded = download_radar(slug, folder)
    if downloaded:
        return downloaded

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{slug}.svg"
    path = folder / filename
    if not path.exists():
        grid = []
        for value in range(0, 1025, 64):
            grid.append(f'<line x1="{value}" y1="0" x2="{value}" y2="1024"/>')
            grid.append(f'<line x1="0" y1="{value}" x2="1024" y2="{value}"/>')
        path.write_text(
            SVG_TEMPLATE.format(grid="\n    ".join(grid), name=name.upper()),
            encoding="utf-8",
        )
    return f"maps/{filename}"
