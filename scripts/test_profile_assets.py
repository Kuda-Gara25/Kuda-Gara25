#!/usr/bin/env python3
"""Unit tests verifying all Kuda-Gara25 profile presentation assets & invariants.

Drafted with Qwen 3.5 9B Local and audited/hardened by Gemini Neon (XML namespace
handling, inverted 3D-dir predicate fix, and dark-mode tile verification).
"""

from __future__ import annotations

import os
import pathlib
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestProfileAssets(unittest.TestCase):
    def _get_local_assets(self) -> list[str]:
        readme_path = ROOT / "README.md"
        self.assertTrue(readme_path.exists(), f"README.md not found at {ROOT}")
        content = readme_path.read_text(encoding="utf-8")

        assets: list[str] = []
        pattern = re.compile(r'(?:srcset|src)\s*=\s*"([^"]+)"', re.IGNORECASE)
        for match in pattern.finditer(content):
            val = match.group(1).strip()
            if not (val.startswith("http://") or val.startswith("https://")):
                assets.append(val)
        return assets

    def test_no_banned_external_services(self) -> None:
        """Invariant #1: Zero dependency on rate-limited/flaky third-party stat/icon servers."""
        content = (ROOT / "README.md").read_text(encoding="utf-8")
        banned = [
            "github-readme-stats.vercel.app",
            "skillicons.dev",
            "streak-stats.demolab.com",
        ]
        for host in banned:
            self.assertNotIn(host, content, f"Banned external host '{host}' found in README.md")

    def test_readme_local_assets_exist(self) -> None:
        """Verify every local src/srcset referenced in README.md exists on disk."""
        local_assets = self._get_local_assets()
        self.assertGreater(len(local_assets), 20, "Expected local icons and stat cards in README.md")

        require_3d = os.environ.get("REQUIRE_3D_CONTRIB") == "1" or (ROOT / "profile-3d-contrib").exists()

        for asset in local_assets:
            path = ROOT / asset
            if asset.startswith("profile-3d-contrib/"):
                if require_3d:
                    self.assertTrue(path.exists(), f"Missing 3D contrib SVG: {asset}")
            else:
                self.assertTrue(path.exists(), f"Missing local asset referenced in README.md: {asset}")

    def test_all_svgs_valid_xml_and_viewbox(self) -> None:
        """Verify all SVG files are valid XML with proper <svg> root and viewBox or dimensions."""
        dirs = [ROOT / "assets" / "icons", ROOT / "assets" / "tech", ROOT / "assets" / "stats"]
        if (ROOT / "profile-3d-contrib").exists():
            dirs.append(ROOT / "profile-3d-contrib")

        checked = 0
        for d in dirs:
            self.assertTrue(d.exists(), f"Expected SVG directory missing: {d}")
            for svg_path in sorted(d.glob("*.svg")):
                tree = ET.parse(svg_path)
                root = tree.getroot()
                self.assertTrue(root.tag.endswith("svg"), f"{svg_path.name}: root tag is {root.tag}")
                has_viewbox = bool((root.get("viewBox") or "").strip())
                has_dims = bool((root.get("width") or "").strip() and (root.get("height") or "").strip())
                self.assertTrue(
                    has_viewbox or has_dims,
                    f"{svg_path.name}: missing viewBox and width/height attributes",
                )
                checked += 1

        self.assertGreaterEqual(checked, 26, f"Expected at least 26 SVGs, checked {checked}")

    def test_tech_and_icon_svgs_dark_mode_safe(self) -> None:
        """Invariant #5: 19 tech icons in #161b22 tiles + project emblem, zero invisible #000 fills."""
        tech_svgs = sorted((ROOT / "assets" / "tech").glob("*.svg"))
        icon_svgs = sorted((ROOT / "assets" / "icons").glob("*.svg"))

        self.assertEqual(len(tech_svgs), 19, f"Expected 19 tech icons, found {len(tech_svgs)}")
        self.assertGreaterEqual(len(icon_svgs), 1, "Expected at least 1 project icon in assets/icons/")

        for svg_path in tech_svgs:
            root = ET.parse(svg_path).getroot()
            has_slate_tile = any(
                elem.tag.endswith("rect") and (elem.get("fill") or "").lower() == "#161b22"
                for elem in root
            )
            self.assertTrue(has_slate_tile, f"{svg_path.name}: missing #161b22 dark/light-safe tile rect")

            for elem in root.iter():
                fill = (elem.get("fill") or "").strip().lower()
                self.assertNotIn(fill, {"#000", "#000000", "black"}, f"{svg_path.name}: raw black fill found")

        for svg_path in icon_svgs:
            root = ET.parse(svg_path).getroot()
            for elem in root.iter():
                fill = (elem.get("fill") or "").strip().lower()
                self.assertNotIn(fill, {"#000", "#000000", "black"}, f"{svg_path.name}: raw black fill found")

    def test_top_langs_min_segment_width(self) -> None:
        """Invariant #4: All language segments in top-langs bar must be >= 8.0px wide."""
        for name in ("top-langs-dark.svg", "top-langs-light.svg"):
            svg_path = ROOT / "assets" / "stats" / name
            self.assertTrue(svg_path.exists(), f"Missing {name}")
            root = ET.parse(svg_path).getroot()

            bar_groups = [
                el
                for el in root.iter()
                if el.tag.endswith("g") and "lang-bar-clip" in (el.get("clip-path") or "")
            ]
            self.assertEqual(len(bar_groups), 1, f"{name}: expected 1 clipped language bar group")

            rects = [el for el in bar_groups[0] if el.tag.endswith("rect")]
            self.assertGreaterEqual(len(rects), 2, f"{name}: expected >=2 language bar segments")
            total_w = 0.0
            for rect in rects:
                w = float(rect.get("width", "0"))
                self.assertGreaterEqual(w, 8.0, f"{name}: language bar segment {w}px < 8.0px")
                total_w += w
            self.assertAlmostEqual(total_w, 280.0, delta=0.2, msg=f"{name}: total bar width != 280px")

    def test_workflow_invariants(self) -> None:
        """Invariant #7: Unified daily workflow has pinned 3D action, stats script, PAT fallback & [skip ci]."""
        wf = (ROOT / ".github" / "workflows" / "update-profile.yml").read_text(encoding="utf-8")
        for token in (
            "yoshi389111/github-profile-3d-contrib@v0.9.3",
            "scripts/generate_stats_svgs.py",
            "secrets.PROFILE_STATS_PAT || secrets.GITHUB_TOKEN",
            "[skip ci]",
        ):
            self.assertIn(token, wf, f"Workflow missing required token: {token}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
