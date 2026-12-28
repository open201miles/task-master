"""Check the self-contained task-master hints without requiring an installed host or skills."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = "task-master"


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def words(text):
    folded = text.casefold().replace("ü", "ue").replace("ä", "ae").replace("ö", "oe")
    return set(re.findall(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", folded))


class TestRoutingMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("semantic-persona-routing.map.v1.json")
        cls.experts = cls.data["roles"]["experts"]

    def test_exact_manifest_links_and_candidate_only(self):
        declared = [r["id"] for r in read("ellmos-module.v2.json")["roles"]]
        self.assertEqual(self.data["schema"], "semantic-persona-routing.map.v1")
        self.assertEqual(self.data["personas"], [])
        self.assertEqual(self.data["skills"], [{"id": "pingpong", "name": "pingpong"}])
        group, = self.data["roles"]["coordinators"]
        self.assertEqual(group["id"], MODULE)
        self.assertEqual(group["personas"], [])
        self.assertCountEqual(group["experts"], declared)
        self.assertCountEqual([row["id"] for row in self.experts], declared)
        for row in [group, *self.experts]:
            self.assertTrue(row["name"].strip() and row["description"].strip())
        for row in self.experts:
            self.assertEqual(row["source_ref"], f"{MODULE}:{row['id']}")
            self.assertEqual(row["parent_roles"], [MODULE])
            self.assertEqual(row["personas"], [])
            self.assertEqual(row["endpoint_skills"], [])
            candidate = [{"skill": "pingpong", "resolution": "lexical-candidate"}]
            self.assertEqual(row["candidate_skills"], candidate if row["id"] == "pingpong" else [])

    def test_complete_signal_groups(self):
        # Exercise only the declarative word groups. The host owns negation and explicit choices.
        def matches(text):
            terms = words(text)
            return {r["id"] for r in self.experts if any(words(" ".join(group)) <= terms for group in r["signals"])}

        for expert in self.experts:
            self.assertTrue(1 <= len(expert["signals"]) <= 32)
            for group in expert["signals"]:
                self.assertIsInstance(group, list)
                self.assertTrue(2 <= len(group) <= 8)
                self.assertTrue(all(w.isalnum() and len(w) <= 64 for w in group))
                self.assertEqual(matches(" ".join(group)), {expert["id"]})
        for role, de, en in [
            ("taskwriter", "Bitte das Ticket ausformulieren", "Formulate the task"),
            ("tasksolver", "Offenes Ticket abarbeiten", "Complete the task"),
            ("maintainer", "Projektordner aufräumen", "Organize project folders"),
            ("operator", "Aufgabenrollen rotieren", "Rotate task roles"),
            ("pingpong", "ListenSync prüfen", "Check ListenSync"),
        ]:
            for text in (de, en):
                with self.subTest(text=text):
                    self.assertEqual(matches(text), {role})
        for text in ("Ticket", "Text ausformulieren", "Aufgaben prüfen", "Check project status",
                     "Complete report", "Rotate images", "ListenSync", "Ordner öffnen"):
            self.assertEqual(matches(text), set())
        self.assertEqual(matches("Ticket ausformulieren und Projektordner aufräumen"), {"taskwriter", "maintainer"})
