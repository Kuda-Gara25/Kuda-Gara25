#!/usr/bin/env python3
"""One-shot tech icon vendoring & custom vector emblem generator for Kuda-Gara25/Kuda-Gara25.

Downloads official Devicon SVGs via jsDelivr CDN, normalizes them into uniform
256x256 Dark/Light-safe rounded tiles (#161b22 fill, #30363d border) matching
the profile's Slate & Cyan-Blue (#1793D1) design system, and builds custom
vector emblems for HLSL, Direct3D 12, ONNX, Cargo, and larp-antigravity.
"""

from __future__ import annotations

import pathlib
import re
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
TECH_DIR = ROOT / "assets" / "tech"
ICONS_DIR = ROOT / "assets" / "icons"

DEVICON_BASE = "https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons"

# Mapping: output filename -> (devicon relative path, optional monochrome fill override)
DEVICON_SOURCES: dict[str, tuple[str, str | None]] = {
    "rust": ("rust/rust-original.svg", "#F74C00"),
    "cpp": ("cplusplus/cplusplus-original.svg", None),
    "c": ("c/c-original.svg", None),
    "python": ("python/python-original.svg", None),
    "powershell": ("powershell/powershell-original.svg", None),
    "bash": ("bash/bash-plain.svg", "#4EAA25"),
    "vulkan": ("vulkan/vulkan-original.svg", None),
    "qt": ("qt/qt-original.svg", None),
    "windows": ("windows11/windows11-original.svg", None),
    "linux": ("linux/linux-plain.svg", "#E6EDF3"),
    "cmake": ("cmake/cmake-original.svg", None),
    "git": ("git/git-original.svg", None),
    "githubactions": ("githubactions/githubactions-original.svg", None),
    "vscode": ("vscode/vscode-original.svg", None),
    "markdown": ("markdown/markdown-original.svg", "#E6EDF3"),
}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Kuda-Gara25-Profile-Builder/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def extract_viewbox_and_inner(svg_text: str) -> tuple[str, str]:
    """Extract viewBox and inner markup from a source SVG string."""
    # Remove XML declaration or doctype if present
    cleaned = re.sub(r"<\?xml[^>]*\?>", "", svg_text, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"<!DOCTYPE[^>]*>", "", cleaned, flags=re.IGNORECASE).strip()
    m = re.search(r"<svg\b([^>]*)>(.*)</svg>", cleaned, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        raise ValueError("Invalid SVG markup: missing <svg> root")
    attrs, inner = m.group(1), m.group(2).strip()
    vb_match = re.search(r'viewBox\s*=\s*["\']([^"\']+)["\']', attrs, flags=re.IGNORECASE)
    viewbox = vb_match.group(1) if vb_match else "0 0 128 128"
    return viewbox, inner


def namespace_ids(inner: str, prefix: str) -> str:
    """Prefix internal SVG IDs so symbols/gradients never collide."""
    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    result = inner
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"{prefix}_{old_id}"
        result = result.replace(f'id="{old_id}"', f'id="{new_id}"')
        result = result.replace(f"url(#{old_id})", f"url(#{new_id})")
        result = result.replace(f'href="#{old_id}"', f'href="#{new_id}"')
        result = result.replace(f'xlink:href="#{old_id}"', f'xlink:href="#{new_id}"')
    return result


def recolor_monochrome(inner: str, color: str) -> str:
    """Replace pure black/dark monochrome fills or add fill on untinted paths."""
    # Replace explicit dark monochrome fills (#000, #000000, black, #181717, #24292e, #293138)
    updated = re.sub(
        r'fill\s*=\s*["\'](#000000|#000|black|#181717|#24292e|#293138)["\']',
        f'fill="{color}"',
        inner,
        flags=re.IGNORECASE,
    )
    # Replace CSS fill:#000 inside style attributes
    updated = re.sub(
        r"fill\s*:\s*(#000000|#000|black)\b",
        f"fill:{color}",
        updated,
        flags=re.IGNORECASE,
    )
    # Wrap in a <g fill="color"> so paths without explicit fill inherit color
    return f'<g fill="{color}">{updated}</g>'


def wrap_in_tile(name: str, viewbox: str, inner: str, pad: int = 38) -> str:
    """Wrap inner SVG graphics inside a cohesive 256x256 Slate tile."""
    size = 256 - 2 * pad
    # Avoid xlink namespace issues by normalizing xlink:href -> href when xlink not declared
    inner = inner.replace("xlink:href=", "href=")
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="{name}">
  <rect x="4" y="4" width="248" height="248" rx="52" fill="#161b22" stroke="#30363d" stroke-width="6"/>
  <svg x="{pad}" y="{pad}" width="{size}" height="{size}" viewBox="{viewbox}">
    {inner}
  </svg>
</svg>
"""
    # Validate strict XML well-formedness
    ET.fromstring(svg)
    return svg


def build_custom_tech_svgs() -> dict[str, str]:
    """Build crisp bespoke vector tiles for HLSL, Direct3D 12, ONNX, and Cargo."""
    custom: dict[str, str] = {}

    # HLSL / DXIL Shader Prism Icon
    custom["hlsl"] = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="HLSL">
  <defs>
    <linearGradient id="hlsl_g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#1793D1"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="248" height="248" rx="52" fill="#161b22" stroke="#30363d" stroke-width="6"/>
  <polygon points="128,36 206,80 206,154 128,198 50,154 50,80" fill="none" stroke="url(#hlsl_g)" stroke-width="10" stroke-linejoin="round"/>
  <polygon points="128,36 206,80 128,124 50,80" fill="#1793D1" fill-opacity="0.28"/>
  <polygon points="128,124 206,80 206,154 128,198" fill="#1793D1" fill-opacity="0.14"/>
  <line x1="128" y1="124" x2="128" y2="198" stroke="#38bdf8" stroke-width="7"/>
  <text x="128" y="228" text-anchor="middle" font-family="'Segoe UI', Ubuntu, Sans-Serif" font-size="38" font-weight="800" letter-spacing="3" fill="#e6edf3">HLSL</text>
</svg>
"""

    # Direct3D 12 Emblem
    custom["directx12"] = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="Direct3D 12">
  <defs>
    <linearGradient id="dx12_g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#22c55e"/>
      <stop offset="100%" stop-color="#107c10"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="248" height="248" rx="52" fill="#161b22" stroke="#30363d" stroke-width="6"/>
  <path d="M58 58 L198 198 M198 58 L58 198" stroke="url(#dx12_g)" stroke-width="22" stroke-linecap="round"/>
  <circle cx="128" cy="128" r="76" fill="none" stroke="#22c55e" stroke-opacity="0.35" stroke-width="6"/>
  <rect x="74" y="102" width="108" height="52" rx="12" fill="#0d1117" stroke="#22c55e" stroke-width="5"/>
  <text x="128" y="139" text-anchor="middle" font-family="'Segoe UI', Ubuntu, Sans-Serif" font-size="34" font-weight="800" fill="#e6edf3">DX12</text>
</svg>
"""

    # ONNX Runtime Neural Graph Icon
    custom["onnx"] = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="ONNX Runtime">
  <rect x="4" y="4" width="248" height="248" rx="52" fill="#161b22" stroke="#30363d" stroke-width="6"/>
  <g stroke="#1793D1" stroke-width="7" stroke-linecap="round">
    <line x1="76" y1="74" x2="180" y2="74"/>
    <line x1="76" y1="74" x2="128" y2="138"/>
    <line x1="180" y1="74" x2="128" y2="138"/>
    <line x1="76" y1="74" x2="76" y2="152"/>
    <line x1="180" y1="74" x2="180" y2="152"/>
    <line x1="76" y1="152" x2="180" y2="152"/>
  </g>
  <circle cx="76" cy="74" r="16" fill="#0d1117" stroke="#38bdf8" stroke-width="7"/>
  <circle cx="180" cy="74" r="16" fill="#0d1117" stroke="#38bdf8" stroke-width="7"/>
  <circle cx="128" cy="138" r="18" fill="#1793D1" stroke="#e6edf3" stroke-width="5"/>
  <circle cx="76" cy="152" r="14" fill="#0d1117" stroke="#1793D1" stroke-width="6"/>
  <circle cx="180" cy="152" r="14" fill="#0d1117" stroke="#1793D1" stroke-width="6"/>
  <text x="128" y="216" text-anchor="middle" font-family="'Segoe UI', Ubuntu, Sans-Serif" font-size="36" font-weight="800" letter-spacing="2" fill="#e6edf3">ONNX</text>
</svg>
"""

    # Cargo Crate Package Icon
    custom["cargo"] = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="Cargo">
  <rect x="4" y="4" width="248" height="248" rx="52" fill="#161b22" stroke="#30363d" stroke-width="6"/>
  <polygon points="128,44 202,84 128,124 54,84" fill="#e6a23c"/>
  <polygon points="54,84 128,124 128,204 54,164" fill="#c77d1e"/>
  <polygon points="202,84 128,124 128,204 202,164" fill="#9a5b13"/>
  <path d="M128,44 L202,84 L202,164 L128,204 L54,164 L54,84 Z" fill="none" stroke="#f5d08a" stroke-width="6" stroke-linejoin="round"/>
  <line x1="128" y1="124" x2="128" y2="204" stroke="#f5d08a" stroke-width="6"/>
  <line x1="88" y1="66" x2="162" y2="106" stroke="#7c470b" stroke-width="8"/>
</svg>
"""

    for name, svg in custom.items():
        ET.fromstring(svg)
    return custom


def build_larp_project_icon() -> str:
    """Build custom 128x128 emblem for larp-antigravity (D3D12/Shader Antigravity Prism)."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128" role="img" aria-label="larp-antigravity">
  <defs>
    <linearGradient id="larp_bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#1c2430"/>
      <stop offset="100%" stop-color="#0d1117"/>
    </linearGradient>
    <linearGradient id="larp_accent" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#58a6ff"/>
      <stop offset="100%" stop-color="#1793D1"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="120" height="120" rx="26" fill="url(#larp_bg)" stroke="#1793D1" stroke-width="4"/>
  <!-- Outer isometric shader prism -->
  <polygon points="64,18 104,41 104,87 64,110 24,87 24,41" fill="none" stroke="url(#larp_accent)" stroke-width="4.5" stroke-linejoin="round"/>
  <!-- Upper lit face -->
  <polygon points="64,18 104,41 64,64 24,41" fill="#1793D1" fill-opacity="0.30"/>
  <!-- Right face -->
  <polygon points="104,41 104,87 64,110 64,64" fill="#1793D1" fill-opacity="0.16"/>
  <!-- Inner antigravity delta / shader core -->
  <polygon points="64,34 86,78 64,68 42,78" fill="#e6edf3"/>
  <polygon points="64,34 86,78 64,68" fill="#58a6ff" fill-opacity="0.55"/>
  <!-- Pipeline scanline accents -->
  <line x1="64" y1="74" x2="64" y2="108" stroke="#58a6ff" stroke-width="3" stroke-dasharray="4 4"/>
</svg>
"""
    ET.fromstring(svg)
    return svg


def main() -> None:
    TECH_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Vendor official Devicons into consistent Dark/Light-safe tiles
    for name, (rel_path, mono_color) in DEVICON_SOURCES.items():
        url = f"{DEVICON_BASE}/{rel_path}"
        raw_svg = fetch_text(url)
        viewbox, inner = extract_viewbox_and_inner(raw_svg)
        inner = namespace_ids(inner, name)
        if mono_color:
            inner = recolor_monochrome(inner, mono_color)
        tiled_svg = wrap_in_tile(name, viewbox, inner)
        (TECH_DIR / f"{name}.svg").write_text(tiled_svg, encoding="utf-8")
        print(f"[OK] vendored assets/tech/{name}.svg ({len(tiled_svg)} bytes)")

    # 2. Write custom tech SVG tiles
    for name, svg in build_custom_tech_svgs().items():
        (TECH_DIR / f"{name}.svg").write_text(svg, encoding="utf-8")
        print(f"[OK] built    assets/tech/{name}.svg ({len(svg)} bytes)")

    # 3. Write flagship project emblem
    larp_svg = build_larp_project_icon()
    (ICONS_DIR / "larp-antigravity.svg").write_text(larp_svg, encoding="utf-8")
    print(f"[OK] built    assets/icons/larp-antigravity.svg ({len(larp_svg)} bytes)")


if __name__ == "__main__":
    main()
