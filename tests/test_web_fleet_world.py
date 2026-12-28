"""All data is synthetic. Portable world import needs no game or network."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.results import open_saved_report, result_steps
from swg_test_studio.web_fleet import world


BUILD = "0123456789abcdef" * 4


def tick(game, at, actors, process=1):
    return dict(process=process, game=game, window=[at, at + 50], actors=list(actors))


def cohort(n=2):
    clients = [dict(actor=i, samples=[[1000,0], [3000,100], [5000,200], [7000,300]],
                    hud=[1000, 7000], logout_ms=8000, roster_ms=9000,
                    closed_ms=10000, clean=True, offline_ms=[12000, 15000])
               for i in range(1, n + 1)]
    actors = range(1, n + 1)
    return dict(schema=world.SCHEMA, sha256=BUILD, clients=clients,
                ticks=[tick(1, 1600, actors), tick(2, 6200, actors)])


class WorldTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "evidence.json"
        self.out = self.path.parent / "review"

    def publish(self, doc):
        self.path.write_text(json.dumps(doc), encoding="utf8")
        return world.import_world(self.path, self.out, expected_sha=BUILD)

    def test_verified_observations_and_portable_studio_report(self):
        data = cohort()
        summary = self.publish(data)
        self.assertTrue(summary["passed"] and summary["cleanup_ok"])
        self.assertEqual(summary["kind"], "world")
        self.assertEqual((summary["total"], summary["valid"], summary["peak_world"]), (2,2,2))
        self.assertEqual(summary["witness_ms"], [[1600,1650],[6200,6250]])
        self.assertEqual(summary, json.loads((self.out / "fleet-summary.json").read_text()))
        source, = open_saved_report(self.out / "batch-result.json").values()
        self.assertEqual([x.status for x in result_steps(source)], ["Passed"] * 3)
        self.assertTrue((self.out / "batch-junit.xml").is_file())
        with self.assertRaises(FileExistsError):
            self.publish(data)

    def test_missing_reads_cannot_promote_client_occupancy(self):
        for count in (0, 1):
            data = cohort()
            del data["ticks"][count:]
            summary = world.summarize_world(data)
            self.assertEqual((summary["peak_clients"], summary["peak_world"]), (2,0))
            self.assertFalse(summary["passed"])

    def test_same_authority_and_distinct_advancing_ticks(self):
        for changed in ({"game":1}, {"process":2}, {"window":[1650,1750]}):
            data = cohort()
            data["ticks"][1].update(changed)
            self.assertEqual(world.summarize_world(data)["peak_world"], 0)

    def test_separate_actor_observations_do_not_add_up(self):
        data = cohort()
        data["ticks"] = [tick(1,1600,[1]), tick(2,1700,[2]), tick(3,6100,[1]), tick(4,6200,[2])]
        summary = self.publish(data)
        self.assertEqual((summary["valid"], summary["peak_clients"], summary["peak_world"]), (2,2,1))
        self.assertFalse(summary["passed"])
        self.assertFalse(json.loads((self.out / "batch-result.json").read_text())["passed"])
        source, = open_saved_report(self.out / "batch-result.json").values()
        self.assertEqual([s.status for s in result_steps(source)], ["Passed","Passed","Failed"])

    def test_partial_group_intersection_and_no_population_swapping(self):
        data = cohort(3)
        data["ticks"] = [tick(1,1600,[1,2]), tick(2,2600,[2,3]), tick(3,6200,[1,3])]
        result = world.summarize_world(data)
        self.assertEqual((result["valid"], result["peak_world"]), (3,1))
        self.assertFalse(result["passed"])

    def test_advance_must_cover_whole_observation_and_hud(self):
        for change in (dict(hud=[3000,7000]), dict(hud=[1000,5000]),
                       dict(samples=[[1000,1],[3000,1],[5000,2],[7000,3]]),
                       dict(samples=[[1000,1],[6900,12],[7000,12]], hud=[6900,7000])):
            data = cohort()
            data["clients"][1].update(change)
            self.assertEqual(world.summarize_world(data)["peak_world"], 1)
        data = cohort()
        data["ticks"][0]["window"] = [999,1050]
        self.assertEqual(world.summarize_world(data)["peak_world"], 0)
        data["ticks"][0]["window"] = [1000,1050]
        data["ticks"][1]["window"] = [6950,7000]
        self.assertTrue(world.summarize_world(data)["passed"])

    def test_gap_is_not_evidence_but_two_separate_reads_do_not_claim_duration(self):
        data = cohort(1)
        data["clients"][0].update(samples=[[500,1],[7000,2]],hud=[500,7000])
        self.assertEqual(world.summarize_world(data)["peak_clients"], 0)
        data = cohort(1)
        data["clients"][0]["samples"][2][1] = 100
        self.assertTrue(world.summarize_world(data)["passed"])
        data["ticks"][1]["window"] = [3100,3150]
        self.assertFalse(world.summarize_world(data)["passed"])

    def test_cleanup_required_per_actor(self):
        for change in (dict(clean=False), dict(offline_ms=[]), dict(offline_ms=[11000])):
            data = cohort()
            data["clients"][0].update(change)
            result = world.summarize_world(data)
            self.assertFalse(result["cleanup_ok"] or result["passed"])
            self.assertEqual((result["valid"], result["peak_world"]), (1,1))

    def test_bad_lifecycle_and_counter_types(self):
        for change in (dict(actor=2), dict(clean=1), dict(offline_ms=[9000,11000]),
                       dict(offline_ms=[12000,12000]), dict(offline_ms=[True,13000]),
                       dict(roster_ms=7000), dict(logout_ms=6500), dict(closed_ms=8500),
                       dict(samples=[[1000,1],[1000,2]]), dict(samples=[[1000,3],[2000,1]]),
                       dict(samples=[[1000,True],[2000,5]]), dict(samples=[[1000,1],[11000,2]]),
                       dict(samples=[[1000,1],[2000,1_000_002]])):
            data = cohort()
            data["clients"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                world.summarize_world(data)

    def test_invalid_server_records(self):
        for change in (dict(process=True), dict(game=False), dict(window=[100,100]),
                       dict(window=[1500,1750]),dict(actors=[0]),dict(actors=[1,1]),
                       dict(actors=[1,True]), dict(actors=[3]), dict(actors=[])):
            data = cohort()
            data["ticks"][1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                world.summarize_world(data)

    def test_strict_shape_redacts_errors_and_rejects_wrong_digest(self):
        for where in ("root","clients","ticks"):
            data = cohort()
            (data if where == "root" else data[where][0])["foreign"] = "sensitive-placeholder"
            with self.assertRaises(ValueError) as exc:
                self.publish(data)
            self.assertNotIn("sensitive-placeholder", str(exc.exception))
        for data in (dict(cohort(), schema="obsolete"), dict(cohort(), sha256=BUILD[:8]),
                     dict(cohort(), sha256="a"*64), cohort(0), cohort(129)):
            with self.assertRaises(ValueError):
                self.publish(data)
        self.assertFalse(self.out.exists())

    def test_file_validation(self):
        for raw in ('{"x":1,"x":1}', '{"x":NaN}', '[]', '{'):
            self.path.write_text(raw)
            with self.assertRaises(ValueError):
                world.import_world(self.path, self.out)
        with patch.object(world, "MAX_BYTES", 8), self.assertRaises(ValueError):
            self.publish(cohort())
        if os.name == "posix":
            link = self.path.with_name("alias")
            link.symlink_to(self.path)
            with self.assertRaises(ValueError):
                world.import_world(link, self.out)
        self.assertFalse(self.out.exists())

    def test_high_width_is_pure_and_uses_every_actor(self):
        data = cohort(128)
        original = deepcopy(data)
        self.assertEqual(world.summarize_world(data)["peak_world"], 128)
        self.assertEqual(data, original)
        data["ticks"][0]["actors"].pop()
        self.assertEqual(world.summarize_world(data)["peak_world"], 127)
