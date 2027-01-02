"""Unit tests for web_fleet.fixtures and the `web-fleet fixtures` CLI subcommand."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from swg_test_studio import cli
from swg_test_studio.web_fleet.fixtures import (
    BAZAAR_CATEGORIES,
    NormalModeProofPlan,
    bazaar_seed_manifest,
    fixture_recipe,
    list_recipes,
    preflight_rig_state,
    validate_qa_local_options,
)


class TestWebFleetFixtures(unittest.TestCase):
    def test_normal_mode_handoff_allows_plain_verify(self):
        plan = NormalModeProofPlan(setup_commands=(), verify_actions=("open bazaar",))
        self.assertFalse(plan.uses_godmode_setup())
        self.assertTrue(plan.has_normal_mode_handoff())
        self.assertEqual(plan.require_normal_mode_handoff(), ["/setgodmode 0"])

    def test_normal_mode_handoff_accepts_godmode_then_zero(self):
        plan = NormalModeProofPlan(
            setup_commands=("/setgodmode 1", "/teleport 3523 -4799", "/setgodmode 0"),
            verify_actions=("inspect terminal",),
        )
        self.assertTrue(plan.uses_godmode_setup())
        self.assertTrue(plan.has_normal_mode_handoff())
        self.assertEqual(plan.require_normal_mode_handoff()[-1], "/setgodmode 0")

    def test_normal_mode_handoff_rejects_missing_reset(self):
        plan = NormalModeProofPlan(
            setup_commands=("/setgodmode 1", "/teleport 3523 -4799"),
            verify_actions=("inspect terminal",),
        )
        self.assertFalse(plan.has_normal_mode_handoff())
        with self.assertRaises(ValueError):
            plan.require_normal_mode_handoff()

    def test_normal_mode_handoff_rejects_godmode_in_verify(self):
        with self.assertRaises(ValueError):
            NormalModeProofPlan(
                setup_commands=("/setgodmode 0",),
                verify_actions=("/setgodmode 1",),
            )

    def test_bazaar_seed_manifest_and_recipes(self):
        manifest = bazaar_seed_manifest(min_listings_per_category=3)
        self.assertEqual(manifest["total_target_listings"], len(BAZAAR_CATEGORIES) * 3)
        self.assertEqual(manifest["handoff_command"], "/setgodmode 0")
        with self.assertRaises(ValueError):
            bazaar_seed_manifest(categories=("invalid_cat",))

        frog = fixture_recipe("blue_frog_grant", profession="medic", level=90, credits=50000)
        self.assertEqual(frog["handoff_command"], "/setgodmode 0")
        warp = fixture_recipe("planet_warp", planet="naboo", x=-5023, z=4199)
        self.assertEqual(warp["setup_commands"], ["/setgodmode 1", "/teleport -5023 4199"])
        evt = fixture_recipe("event_profile", profile="loveday")
        self.assertEqual(evt["overrides"]["loveday"], "true")
        self.assertIn("bazaar_seed", list_recipes()["recipes"])

    def test_preflight_rig_state_detects_stale_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            rig_a = Path(tmp) / "rig-a"
            rig_b = Path(tmp) / "rig-b"
            (rig_a / "seats").mkdir(parents=True)
            (rig_b / "seats").mkdir(parents=True)
            (rig_a / "seats" / "up.json").write_text("{}\n", encoding="utf-8")
            (rig_a / "seats" / "1.working").write_text("{}\n", encoding="utf-8")

            dirty = preflight_rig_state([rig_a, rig_b])
            self.assertFalse(dirty["clean"])
            self.assertEqual(dirty["cleanup_count"], 2)

            (rig_a / "seats" / "up.json").unlink()
            (rig_a / "seats" / "1.working").unlink()
            clean = preflight_rig_state([rig_a, rig_b])
            self.assertTrue(clean["clean"])
            self.assertEqual(clean["cleanup_count"], 0)

    def test_preflight_rig_state_checks_seat_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            rig = Path(tmp) / "rig-a"
            seats = rig / "seats"
            for name in ("s1", "s2", "s3", "s4"):
                (seats / name).mkdir(parents=True)

            # s1: unresolved entry (no .in.done or .in.out)
            (seats / "s1" / "manual-input.lock").write_text(
                json.dumps({"id": "100-pending", "open": False}) + "\n", encoding="utf-8"
            )
            # s2: open flag set
            (seats / "s2" / "manual-input.lock").write_text(
                json.dumps({"id": "200-open", "open": True}) + "\n", encoding="utf-8"
            )
            (seats / "200-open.in.done").write_text("{}\n", encoding="utf-8")
            # s3: .in.out contains error
            (seats / "s3" / "manual-input.lock").write_text(
                json.dumps({"id": "300-err", "open": False}) + "\n", encoding="utf-8"
            )
            (seats / "300-err.in.out").write_text(
                json.dumps({"error": "AssertionError"}) + "\n", encoding="utf-8"
            )
            # s4: clean resolved lock (.in.done + clean .in.out)
            (seats / "s4" / "manual-input.lock").write_text(
                json.dumps({"id": "400-ok", "open": False}) + "\n", encoding="utf-8"
            )
            (seats / "400-ok.in.done").write_text("{}\n", encoding="utf-8")
            (seats / "400-ok.in.out").write_text(
                json.dumps({"ok": True}) + "\n", encoding="utf-8"
            )

            report = preflight_rig_state([rig])
            self.assertFalse(report["clean"])
            self.assertEqual(report["cleanup_count"], 3)
            reasons = {x["seat"]: x["reason"] for x in report["rigs"][0]["stale_seat_locks"]}
            self.assertEqual(
                reasons,
                {
                    "s1": "unresolved_entry",
                    "s2": "open_flag_set",
                    "s3": "error_in_out",
                },
            )

    def test_validate_qa_local_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "localOptions.cfg"
            cfg.write_text(
                "[GameServer]\nidleLogoutTimeSec=86400\nmaxAuctionsPerPlayer=250\n"
                "manufactureTimeOverride=1\nadminGodToAll=true\n",
                encoding="utf-8",
            )
            ok = validate_qa_local_options(cfg)
            self.assertTrue(ok["ready"])
            cfg.write_text("[GameServer]\nidleLogoutTimeSec=300\n", encoding="utf-8")
            bad = validate_qa_local_options(cfg)
            self.assertFalse(bad["ready"])
            self.assertIn("idleLogoutTimeSec", bad["missing_or_mismatched"])

    def test_cli_fixtures_subcommand(self):
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["--workspace", tmp, "web-fleet", "fixtures", "--list-recipes"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["schema"], "swg-fixture-catalog-v1")


if __name__ == "__main__":
    unittest.main()
