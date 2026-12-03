"""Tests for the Corpus module, through its interface only.
run: python3 -m unittest discover -s tests -v
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))

from corpus import Corpus, CorpusError  # noqa: E402

BODY = " ".join(["word"] * 50)  # 50 words: inside the accepted body length


def card(cid, key, title, **over):
    c = {"id": cid, "t": key, "era": "1990", "src": "A Work, 1990", "h": title, "b": BODY,
         "d": "Do one concrete thing on Monday morning.", "tg": ["strategy"], "v": False,
         "added": "2026-11-20T08:00:00Z", "batch": "2026-11-20-01",
         "tr": {"it": ["titolo", "corpo", "usala", "fonte"], "es": ["título", "cuerpo", "úsala", "fuente"], "la": ["titulus"]}}
    c.update(over)
    return c


def write_corpus(root):
    """A three-card corpus, one card per wing; v02 was retired: it is in runs.json but not in cards.json."""
    files = {
        "wings.json": {"ids": ["v", "a", "m"],
                       "names": {"en": {"v": "Valley", "a": "Ancients", "m": "Masters"}, "it": {"v": "Valley", "a": "Antichi", "m": "Maestri"},
                                 "es": {"v": "Valley", "a": "Antiguos", "m": "Maestros"}, "la": {"v": "Vallis", "a": "Antiqui", "m": "Magistri"}},
                       "quota": {"v": 4, "a": 3, "m": 3}},
        "roster.json": {"candidates": [{"w": "a", "g": "", "name": "Seneca", "work": "Letters"},
                                       {"w": "a", "g": "", "name": "Epictetus", "work": "Enchiridion, c. 125"},
                                       {"w": "m", "g": "Effectiveness", "name": "Covey", "work": ""},
                                       {"w": "m", "g": "Effectiveness", "name": "Steve Covey", "work": "The 7 Habits, 1989"},
                                       {"w": "v", "g": "Builders", "name": "Akio Morita", "work": "Made in Japan, 1986"}],
                        "dialogues": ["Seneca ↔ Grove (time as the scarce input)"]},
        "topics.json": {"ids": ["strategy", "focus"],
                        "names": {"en": {"strategy": "Strategy", "focus": "Focus"}, "it": {"strategy": "Strategia", "focus": "Focus"},
                                  "es": {"strategy": "Estrategia", "focus": "Foco"}, "la": {"strategy": "Consilium", "focus": "Intentio"}}},
        "thinkers.json": {"grove": {"n": "Andy Grove", "i": "AG", "r": "CEO", "w": "v", "y": "1936–2016", "names": {}, "roles": {"it": "CEO", "es": "CEO"}},
                          "seneca": {"n": "Seneca", "i": "S", "r": "Stoic", "w": "a", "y": "c. 4 BC–65", "names": {}, "roles": {"it": "Stoico", "es": "Estoico"}},
                          "covey": {"n": "Stephen R. Covey", "i": "SC", "r": "Author", "w": "m", "y": "1932–2012", "names": {}, "roles": {"it": "Autore", "es": "Autor"}}},
        "cards.json": [card("v01", "grove", "Output is the measure of a manager."),
                       card("a01", "seneca", "Time is the only wealth nobody can return."),
                       card("m01", "covey", "Begin with the end in mind.")],
        "duos.json": [{"ids": ["a01", "v01"], "th": "strategy", "br": {"en": "bridge", "it": "ponte", "es": "puente"}}],
        "runs.json": [{"at": "2026-11-10T08:00:00Z", "batch": "seed", "by": "lyceum-curator", "ids": ["v01", "a01", "m01", "v02"],
                       "verified": 0, "sources": {}, "note": ""}],
    }
    for name, obj in files.items():
        with open(os.path.join(root, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)


class CorpusTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name
        write_corpus(self.dir)
        self.corpus = Corpus.open(self.dir)

    def tearDown(self):
        self._tmp.cleanup()

    def read(self, name):
        with open(os.path.join(self.dir, name), "rb") as f:
            return f.read()

    # --- check: the corpus is consistent with itself ---
    def test_check_passes_on_a_consistent_corpus(self):
        self.assertEqual(self.corpus.check(), [])

    def test_check_reports_a_card_whose_thinker_is_unknown(self):
        self.corpus.cards.append(card("v03", "nobody", "A card from nobody."))
        self.assertIn("v03: unknown thinker nobody", self.corpus.check())

    def test_check_reports_a_card_filed_under_the_wrong_wing(self):
        self.corpus.cards.append(card("a02", "grove", "A Valley thinker under an Ancients id."))
        self.assertIn("a02: id series does not match thinker wing", self.corpus.check())

    def test_check_reports_a_dialogue_pointing_to_a_missing_card(self):
        self.corpus.duos.append({"ids": ["a01", "v09"], "th": "strategy", "br": {"en": "x"}})
        self.assertTrue(any("missing card v09" in e for e in self.corpus.check()))

    # --- admit: is this batch allowed in? ---
    def test_admit_accepts_a_valid_batch(self):
        admission = self.corpus.admit([card("v03", "grove", "Meetings are the medium of managerial work.")])
        self.assertEqual(admission.errors, [])

    def test_admit_rejects_an_id_already_in_the_corpus(self):
        errors = self.corpus.admit([card("v01", "grove", "Paranoia keeps a company alive.")]).errors
        self.assertTrue(any("id already used" in e for e in errors))

    def test_admit_rejects_an_id_retired_from_the_corpus(self):
        errors = self.corpus.admit([card("v02", "grove", "Paranoia keeps a company alive.")]).errors
        self.assertTrue(any("id already used" in e for e in errors))

    def test_admit_rejects_a_dialogue_citing_a_retired_card(self):
        duo = {"ids": ["v02", "a01"], "th": "strategy", "br": {"en": "x", "it": "x", "es": "x"}}
        errors = self.corpus.admit([card("m02", "covey", "Sharpen the saw before it dulls.", duo=duo)]).errors
        self.assertTrue(any("duo references unknown card v02" in e for e in errors))

    def test_admit_rejects_a_title_that_restates_an_existing_one(self):
        errors = self.corpus.admit([card("v03", "grove", "Output is the true measure of a manager.")]).errors
        self.assertTrue(any("looks like a duplicate" in e for e in errors))

    def test_admit_rejects_a_dialogue_inside_a_single_wing(self):
        duo = {"ids": ["v01", "v03"], "th": "strategy", "br": {"en": "x", "it": "x", "es": "x"}}
        errors = self.corpus.admit([card("v03", "grove", "Meetings are the medium of managerial work.", duo=duo)]).errors
        self.assertTrue(any("at least two different wings" in e for e in errors))

    def test_admit_requires_a_thinker_object_for_a_new_thinker(self):
        errors = self.corpus.admit([card("a02", "epictetus", "Some things are up to us, others are not.")]).errors
        self.assertTrue(any("new thinker epictetus needs a thinker object" in e for e in errors))

    # --- wings are content, like topics ---
    def open_a_fourth_wing(self):
        self.corpus.wings["ids"].append("s")
        for lang, name in (("en", "Scientists"), ("it", "Scienziati"), ("es", "Científicos"), ("la", "Physici")):
            self.corpus.wings["names"][lang]["s"] = name
        self.corpus.thinkers["curie"] = {"n": "Marie Curie", "i": "MC", "r": "Physicist", "w": "s", "y": "1867–1934",
                                         "names": {}, "roles": {"it": "Fisica", "es": "Física"}}

    def test_a_card_of_an_unknown_wing_is_refused_and_the_message_lists_the_wings(self):
        errors = self.corpus.admit([card("s01", "grove", "Nothing in life is to be feared, only understood.")]).errors
        self.assertIn("[0] s01: bad id (vNN, aNN or mNN)", errors)

    def test_a_new_wing_is_admitted_once_wings_json_names_it(self):
        self.open_a_fourth_wing()
        self.assertEqual(self.corpus.check(), [])
        self.assertEqual(self.corpus.admit([card("s01", "curie", "Nothing in life is to be feared, only understood.")]).errors, [])

    def test_check_reports_a_wing_without_a_name_in_one_language(self):
        self.open_a_fourth_wing()
        del self.corpus.wings["names"]["la"]["s"]
        self.assertIn("wing s: no name in la", self.corpus.check())

    def test_site_data_carries_the_wings_and_their_names(self):
        block = self.corpus.site_data()
        self.assertIn('const WINGS=["v","a","m"];', block)
        self.assertIn('const WINGN={"en":{"v":"Valley","a":"Ancients","m":"Masters"}', block)

    # --- brief: what the curator needs before writing a batch ---
    def test_brief_gives_the_next_id_of_each_wing_counting_retired_ids(self):
        self.assertIn("v03 a02 m02", self.corpus.brief())

    def test_brief_lists_every_card_with_thinker_topics_and_title(self):
        self.assertIn("v01 grove [strategy] | Output is the measure of a manager.", self.corpus.brief())

    def test_brief_offers_only_candidates_not_yet_in_the_corpus(self):
        brief = self.corpus.brief()
        self.assertIn("Epictetus (Enchiridion, c. 125)", brief)
        self.assertIn("Akio Morita (Made in Japan, 1986)", brief)
        self.assertNotIn("Seneca (Letters)", brief)

    def test_brief_recognises_a_candidate_listed_by_surname_only(self):
        candidates = self.corpus.brief().split("## Candidates")[1].split("##")[0]
        self.assertNotIn("Covey", candidates)

    def test_brief_recognises_a_candidate_despite_a_middle_initial_or_a_short_first_name(self):
        candidates = self.corpus.brief().split("## Candidates")[1].split("##")[0]
        self.assertNotIn("Steve Covey", candidates)   # the corpus has him as "Stephen R. Covey"

    def test_brief_keeps_a_candidate_who_only_shares_a_surname_with_a_thinker(self):
        self.corpus.roster["candidates"].append({"w": "a", "g": "", "name": "Lucius Seneca the Elder", "work": "Controversiae"})
        self.corpus.roster["candidates"].append({"w": "v", "g": "", "name": "Robert Grove", "work": "A Work, 2001"})
        candidates = self.corpus.brief().split("## Candidates")[1].split("##")[0]
        self.assertIn("Robert Grove", candidates)

    def test_the_pipeline_does_not_depend_on_the_roster(self):
        os.remove(os.path.join(self.dir, "roster.json"))
        corpus = Corpus.open(self.dir)
        self.assertEqual(corpus.check(), [])
        self.assertEqual(corpus.admit([card("v03", "grove", "Meetings are the medium of managerial work.")]).errors, [])
        self.assertIn("## Candidates not yet in the corpus", corpus.brief())

    def test_brief_states_the_limits_that_admit_enforces(self):
        brief = self.corpus.brief()
        self.assertIn("35-85 words", brief)
        self.assertIn("at most 2 cards per thinker", brief)
        self.assertIn("at most 4 cards per topic", brief)

    def test_brief_prints_the_default_split_from_wings_json(self):
        self.assertIn("v 4 · a 3 · m 3", self.corpus.brief())

    def test_brief_lists_existing_dialogues_so_they_are_not_repeated(self):
        self.assertIn("a01+v01 strategy", self.corpus.brief())

    # --- merge: all or nothing ---
    def new_card_with_thinker_and_duo(self):
        thinker = {"n": "Epictetus", "i": "E", "r": "Stoic teacher", "w": "a", "y": "c. 50–135", "names": {"it": "Epitteto", "la": ""},
                   "roles": {"it": "Maestro stoico", "es": "Maestro estoico"}}
        duo = {"ids": ["a02", "m01"], "th": "focus", "br": {"en": "bridge", "it": "ponte", "es": "puente"}}
        return card("a02", "epictetus", "Some things are up to us, others are not.", thinker=thinker, duo=duo,
                    v=True, source_url="https://example.org/enchiridion")

    def test_merge_adds_the_card_its_thinker_its_dialogue_and_a_run(self):
        run = self.corpus.merge([self.new_card_with_thinker_and_duo()], note="one card",
                                now=datetime.datetime(2026, 12, 3, 8, 0, 0, tzinfo=datetime.timezone.utc))
        self.assertEqual([c["id"] for c in self.corpus.cards][-1], "a02")
        self.assertNotIn("thinker", self.corpus.cards[-1])
        self.assertNotIn("duo", self.corpus.cards[-1])
        self.assertEqual(self.corpus.thinkers["epictetus"]["names"], {"it": "Epitteto"})
        self.assertEqual(self.corpus.duos[-1], {"ids": ["a02", "m01"], "th": "focus", "br": {"en": "bridge", "it": "ponte", "es": "puente"}})
        self.assertEqual(run, {"at": "2026-12-03T08:00:00Z", "batch": "2026-11-20-01", "by": "lyceum-curator", "ids": ["a02"],
                               "verified": 1, "sources": {"a02": "https://example.org/enchiridion"}, "note": "one card"})
        self.assertEqual(self.corpus.runs[-1], run)

    def test_merge_writes_nothing_until_save(self):
        before = self.read("cards.json")
        self.corpus.merge([self.new_card_with_thinker_and_duo()])
        self.assertEqual(self.read("cards.json"), before)
        self.corpus.save()
        self.assertIn("a02", [c["id"] for c in Corpus.open(self.dir).cards])

    def test_merge_refuses_an_invalid_batch_and_leaves_the_corpus_untouched(self):
        with self.assertRaises(CorpusError) as caught:
            self.corpus.merge([card("v01", "grove", "Paranoia keeps a company alive.")])
        self.assertTrue(any("id already used" in e for e in caught.exception.errors))
        self.assertEqual(len(self.corpus.cards), 3)
        self.assertEqual(len(self.corpus.runs), 1)

    def test_merge_does_not_alter_the_batch_it_was_given(self):
        batch = [self.new_card_with_thinker_and_duo()]
        self.corpus.merge(batch)
        self.assertIn("thinker", batch[0])

    def test_save_keeps_the_files_byte_for_byte_when_nothing_changed(self):
        before = {n: self.read(n) for n in ("thinkers.json", "cards.json", "duos.json", "runs.json")}
        self.corpus.save()
        self.assertEqual({n: self.read(n) for n in before}, before)

    # --- site data: what the page receives ---
    def test_site_data_carries_cards_without_curator_only_fields(self):
        self.corpus.merge([self.new_card_with_thinker_and_duo()])
        block = self.corpus.site_data()
        self.assertTrue(block.startswith("const TOPICS="))
        self.assertIn('"id":"a02"', block)
        self.assertNotIn("source_url", block)
        self.assertNotIn("example.org", block)


class LiveCorpusTest(unittest.TestCase):
    def test_the_repository_corpus_is_consistent(self):
        self.assertEqual(Corpus.open().check(), [])


class CommandLineTest(unittest.TestCase):
    """The three scripts are adapters: same commands, same messages, same exit codes as before."""

    def run_script(self, name, *args):
        return subprocess.run([sys.executable, os.path.join(REPO, "scripts", name), *args], capture_output=True, text=True)

    def test_build_writes_the_page_and_reports_the_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "index.html")
            r = self.run_script("build.py", "--out", out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r"^built .*index\.html: \d+ cards \{'v': \d+, 'a': \d+, 'm': \d+\}, \d+ thinkers, \d+ dialogues, \d+ verified\n$")
            with open(out, encoding="utf-8") as f:
                self.assertIn("const CARDS=", f.read())
            self.assertTrue(os.path.exists(os.path.join(tmp, "sw.js")))

    def test_build_pastes_the_progress_module_and_leaves_no_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "index.html")
            self.assertEqual(self.run_script("build.py", "--out", out).returncode, 0)
            with open(out, encoding="utf-8") as f:
                page = f.read()
            self.assertIn("function createProgress(", page)
            self.assertNotIn("__LYCEUM_", page)

    def test_validate_rejects_a_batch_that_reuses_an_id_with_exit_code_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "batch.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump([card("v01", "grove", "A title nobody has used in this library yet.")], f)
            r = self.run_script("validate_batch.py", path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("id already used (ids are never recycled)", r.stdout)
            self.assertRegex(r.stdout, r"\n\d+ error\(s\)\n$")

    def test_brief_prints_a_compact_brief_of_the_repository_corpus(self):
        r = self.run_script("brief.py")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("## Next ids", r.stdout)
        content = os.path.join(REPO, "content")
        inventory = sum(os.path.getsize(os.path.join(content, n)) for n in ("cards.json", "thinkers.json", "duos.json", "runs.json", "topics.json"))
        self.assertLess(len(r.stdout.encode("utf-8")), inventory / 10, "the brief must stay an order of magnitude smaller than the files it replaces")

    def test_merge_writes_nothing_when_the_page_cannot_be_built(self):
        with tempfile.TemporaryDirectory() as tmp:
            for part in ("scripts", "site", "content"):
                shutil.copytree(os.path.join(REPO, part), os.path.join(tmp, part), ignore=shutil.ignore_patterns("__pycache__"))
            template = os.path.join(tmp, "site", "index.template.html")
            with open(template, encoding="utf-8") as f:
                broken = f.read().replace("/*__LYCEUM_DATA__*/", "")
            with open(template, "w", encoding="utf-8") as f:
                f.write(broken)
            corpus = Corpus.open(os.path.join(tmp, "content"))
            thinker = next(k for k, t in corpus.thinkers.items() if t["w"] == "v")
            batch = os.path.join(tmp, "content", "batches", "atomicity.json")
            with open(batch, "w", encoding="utf-8") as f:
                json.dump([card("v999", thinker, "Zyxwv qponm lkjih gfedc placeholder thesis.")], f)
            before = {n: open(os.path.join(tmp, "content", n), "rb").read() for n in ("cards.json", "thinkers.json", "duos.json", "runs.json")}
            r = subprocess.run([sys.executable, os.path.join(tmp, "scripts", "merge_batch.py"), batch], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("template placeholder missing", r.stdout)
            after = {n: open(os.path.join(tmp, "content", n), "rb").read() for n in before}
            self.assertEqual(after, before, "content/ must be untouched when the build fails")

    def test_validate_without_arguments_prints_usage_with_exit_code_2(self):
        r = self.run_script("validate_batch.py")
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage:", r.stdout)


if __name__ == "__main__":
    unittest.main()
