#!/usr/bin/env python3
"""Patch and endpoint tests; no network, game files, or Unity license required."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from apply_leaderboard_patch import (
    MENU_ANCHOR, START_ANCHOR, PREVIEW_ANCHOR, RENDERER_ANCHOR, endpoint_origin, config_source,
    patch_menu, patch_renderer, install,
)

MENU_FIXTURE = "\n".join((MENU_ANCHOR, START_ANCHOR, PREVIEW_ANCHOR))

class LeaderboardPatchTests(unittest.TestCase):
    def test_patches_keep_original_flow(self):
        source = "class MainMenu {\n" + MENU_FIXTURE + "\n}"
        out = patch_menu(source)
        self.assertIn("SetWindow(leaderboardsFull);", out)
        self.assertIn("#if UNITY_IOS && !UNITY_EDITOR", out)
        self.assertIn("IosLeaderboardPanel.Open(this);", out)
        self.assertIn("IosLeaderboardEntryPoint.Install(this);", out)
        self.assertIn("if (leaderboards != null) leaderboards.SetActive(false);", out)
        self.assertEqual(out.count("SetWindow(leaderboardsFull);"), 1)
        renderer = patch_renderer("class PlayerRenderer {\n" + RENDERER_ANCHOR + "\n}")
        self.assertIn("public bool IosLeaderboardHasVisualMod => usingIosSkin;", renderer)

    def test_fail_closed_if_source_changed_or_duplicate(self):
        for text in ("", MENU_ANCHOR + MENU_ANCHOR, patch_menu(MENU_FIXTURE)):
            with self.assertRaises(ValueError):
                patch_menu(text)
        for text in ("", RENDERER_ANCHOR + RENDERER_ANCHOR, patch_renderer(RENDERER_ANCHOR)):
            with self.assertRaises(ValueError):
                patch_renderer(text)

    def test_endpoint_origin(self):
        self.assertEqual(endpoint_origin(""), "")
        self.assertEqual(endpoint_origin("https://Leaderboard.Example.org/"), "https://leaderboard.example.org")
        self.assertEqual(endpoint_origin("https://board.account.workers.dev:443"), "https://board.account.workers.dev")
        for bad in ("http://example.com", "https://example.com/path", "https://example.com/?a=b",
                    "https://user:password@example.com", "https://example.com#fragment",
                    "https://example.com:8080", "https://localhost", "https://127.0.0.1",
                    "https://openbonk-leaderboard.vercel.app", "https://megabonk.leaderboard.gg",
                    "https://api.steampowered.com"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                endpoint_origin(bad)

    def test_default_is_offline(self):
        self.assertIn('Endpoint = "";', config_source(""))
        self.assertIn('GameVersion = "1.0.69";', config_source(""))

    def test_install_dry_run_and_transaction(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            menu = folder / "MainMenu.cs"
            renderer = folder / "PlayerRenderer.cs"
            menu.write_text(MENU_FIXTURE)
            renderer.write_text(RENDERER_ANCHOR)
            with self.assertRaises(ValueError):
                install(folder, "")
            (folder / "IosSkinMods.cs").write_text("// fixture")
            outputs = install(folder, "", dry_run=True)
            self.assertEqual(len(outputs), 5)
            self.assertEqual(menu.read_text(), MENU_FIXTURE)
            self.assertFalse((folder / "IosLeaderboard.cs").exists())
            install(folder, "https://board.example.org")
            self.assertIn("https://board.example.org", (folder / "IosLeaderboardConfig.cs").read_text())
            self.assertIn("IosLeaderboardPanel.Open", menu.read_text())
            with self.assertRaises(ValueError):
                install(folder, "")
            self.assertIn("IosLeaderboardPanel.Open", menu.read_text())

    def test_entry_is_independent_of_legacy_preview(self):
        source = Path(__file__).with_name("IosLeaderboardPanel.cs").read_text()
        self.assertNotIn("leaderboardsFull", source)
        self.assertIn("button.onClick.AddListener(() => IosLeaderboardPanel.Open(menu));", source)
        self.assertIn("menu.tabMenu.activeInHierarchy", source)
        self.assertIn("!IosLeaderboardPanel.IsOpen", source)
        self.assertIn("IOS_LEADERBOARD_ENTRY_READY", source)
        self.assertIn("IOS_LEADERBOARD_PANEL_OPEN", source)
        self.assertIn("Screen.safeArea", source)

    def test_source_contract(self):
        source = Path(__file__).with_name("IosLeaderboard.cs").read_text()
        # Structural safety check supplementing on-device tests, not exhaustive runtime proof.
        self.assertIn('/api/v1/score"', source)
        self.assertIn('/api/v1/leaderboard?period=', source)
        self.assertIn("settings == null || settings.playerName != runName", source)
        self.assertIn("settings == null || settings.playerName != score.playerName || !Configured", source)
        self.assertIn("string finishedRun = runId;\n        runId = null;", source)
        self.assertIn("MyTime.runTimer", source)
        self.assertIn("IosLeaderboardHasVisualMod", source)
        self.assertIn("request.redirectLimit = 0;", source)
        self.assertIn("IOS_LEADERBOARD_SCORE_ACCEPTED", source)

if __name__ == "__main__":
    unittest.main()
