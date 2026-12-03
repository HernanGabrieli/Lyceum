#!/usr/bin/env python3
"""The Lyceum corpus: topics, thinkers, cards, dialogues and runs under content/, with the rules that keep them consistent.

One module owns what build.py, validate_batch.py and merge_batch.py used to repeat:
  Corpus.open(dir)      load the five files (default: content/ of this repo)
  corpus.check()        referential errors inside the corpus; [] when it is consistent
  corpus.admit(batch)   why a curator batch may not come in; .errors == [] when it may
  corpus.merge(batch)   admit, apply and re-check in memory, all or nothing; nothing is written
  corpus.save()         write thinkers, cards, duos and runs
  corpus.site_data()    the data block stamped into the page
The three scripts are command-line adapters over this module, and tests/test_corpus.py goes through it too.
Wings are content, like topics: content/wings.json lists their ids (one letter each), their names in four
languages and the default quota per batch. A card id starts with its thinker's wing letter.
"""
import copy
import datetime
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T_RE = re.compile(r"^[a-z][a-z0-9_]{1,23}$")
LIMITS = {"h": 140, "b": 700, "d": 320, "src": 140, "era": 24}
LANGS = ("it", "es", "la")
WING_LANGS = ("en", "it", "es", "la")
WRITTEN = ("thinkers.json", "cards.json", "duos.json", "runs.json")


def duo_ids(d):
    """A dialogue is a list of 2-3 card ids; the legacy shape {a, v} is accepted."""
    return list(d.get("ids") or [d.get("a"), d.get("v")])


def _norm(s):
    return [w for w in re.sub(r"[^a-z0-9 ]", " ", s.lower()).split() if len(w) > 3]


def _js(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _or_list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " or " + items[-1]


class CorpusError(Exception):
    """A batch or a corpus state that breaks the rules; .errors lists them, one per line."""

    def __init__(self, errors):
        super().__init__("\n".join(errors))
        self.errors = list(errors)


class Admission:
    """The answer to "may this batch come in?": .errors is empty when it may, .ok_line summarises it."""

    def __init__(self, errors, ok_line):
        self.errors, self.ok_line = errors, ok_line


class Corpus:
    def __init__(self, wings, topics, thinkers, cards, duos, runs, directory=None):
        self.wings, self.topics, self.thinkers, self.cards, self.duos, self.runs = wings, topics, thinkers, cards, duos, runs
        self.directory = directory

    @property
    def wing_ids(self):
        return tuple(self.wings["ids"])

    @classmethod
    def open(cls, directory=None):
        directory = directory or os.path.join(ROOT, "content")

        def load(name):
            with open(os.path.join(directory, name), encoding="utf-8") as f:
                return json.load(f)
        return cls(load("wings.json"), load("topics.json"), load("thinkers.json"), load("cards.json"), load("duos.json"),
                   load("runs.json"), directory)

    # ---------- the corpus against itself ----------
    def check(self):
        topics, thinkers, cards, duos = self.topics, self.thinkers, self.cards, self.duos
        WINGS = self.wing_ids
        errs = []
        if len(set(WINGS)) != len(WINGS): errs.append("duplicate wing ids")
        for w in WINGS:
            if not re.match(r"^[a-z]$", str(w)): errs.append(f"wing {w}: id must be one lowercase letter")
            for l in WING_LANGS:
                if not self.wings.get("names", {}).get(l, {}).get(w): errs.append(f"wing {w}: no name in {l}")
        for w in self.wings.get("quota", {}):
            if w not in WINGS: errs.append(f"quota for unknown wing {w}")
        ids = {c["id"] for c in cards}
        if len(ids) != len(cards): errs.append("duplicate card ids")
        for k, t in thinkers.items():
            if t.get("w") not in WINGS: errs.append(f"thinker {k}: wing must be one of {WINGS}")
        for c in cards:
            if c["t"] not in thinkers: errs.append(f"{c['id']}: unknown thinker {c['t']}")
            for t in c["tg"]:
                if t not in topics["ids"]: errs.append(f"{c['id']}: unknown topic {t}")
            if c["t"] in thinkers and thinkers[c["t"]]["w"] != c["id"][0]: errs.append(f"{c['id']}: id series does not match thinker wing")
        for d in duos:
            di = duo_ids(d)
            if not 2 <= len(di) <= 3 or len(set(di)) != len(di): errs.append(f"duo {di}: needs 2-3 distinct cards")
            for i in di:
                if i not in ids: errs.append(f"duo {di}: missing card {i}")
            if d["th"] not in topics["ids"]: errs.append(f"duo {di}: unknown topic")
        return errs

    # ---------- a batch against the corpus ----------
    def admit(self, batch, seed=False):
        """seed: a lane-launch batch (one wing only, topic cap 6), only for opening a new wing."""
        topics, cards, duos, runs = self.topics, self.cards, self.duos, self.runs
        WINGS = self.wing_ids
        ID_RE = re.compile(rf"^[{''.join(WINGS)}]\d{{2,3}}$")
        thinkers = dict(self.thinkers)                          # new thinkers of this batch are noted here, not in the corpus
        TOP = set(topics["ids"]); known_ids = {c["id"] for c in cards}; titles = {c["h"] for c in cards}
        used_ids = known_ids | {i for r in runs for i in r.get("ids", [])}   # ids are never recycled, even after a card is retired
        wing_of = {c["id"]: c["id"][0] for c in cards}          # wing is the id's first letter
        existing_duos = {frozenset(duo_ids(d)) for d in duos}
        errs, bids, per_t, per_top = [], set(), {}, {}
        for c in batch:
            if isinstance(c, dict) and ID_RE.match(str(c.get("id", ""))): wing_of[c["id"]] = c["id"][0]
        for i, c in enumerate(batch):
            tag = f"[{i}] {c.get('id','?')}"
            for k in ("id", "t", "era", "src", "h", "b", "d", "tg", "added", "batch", "tr"):
                if k not in c: errs.append(f"{tag}: missing {k}")
            cid = str(c.get("id", ""))
            if not ID_RE.match(cid): errs.append(f"{tag}: bad id ({_or_list(w + 'NN' for w in WINGS)})")
            if cid in used_ids: errs.append(f"{tag}: id already used (ids are never recycled)")
            if cid in bids: errs.append(f"{tag}: id repeated in batch")
            bids.add(cid)
            for k, mx in LIMITS.items():
                v = c.get(k, "")
                if not isinstance(v, str) or not v or len(v) > mx: errs.append(f"{tag}: {k} empty or longer than {mx}")
            wb = len(str(c.get("b", "")).split())
            if wb and not 35 <= wb <= 85: errs.append(f"{tag}: body has {wb} words (target 45-70)")
            tg = c.get("tg", [])
            if not isinstance(tg, list) or not 1 <= len(tg) <= 3 or not set(tg) <= TOP: errs.append(f"{tag}: bad tg {tg}")
            for t in (tg if isinstance(tg, list) else []): per_top[t] = per_top.get(t, 0) + 1
            t = str(c.get("t", "")); wing = cid[:1]
            if not T_RE.match(t): errs.append(f"{tag}: bad thinker key")
            if t in thinkers:
                if thinkers[t]["w"] != wing: errs.append(f"{tag}: id series {wing} vs thinker wing {thinkers[t]['w']}")
            else:
                th = c.get("thinker")
                if not th: errs.append(f"{tag}: new thinker {t} needs a thinker object")
                else:
                    for k in ("n", "i", "r", "w", "y"):
                        if not th.get(k): errs.append(f"{tag}: thinker.{k} missing")
                    if th.get("w") not in WINGS: errs.append(f"{tag}: thinker.w must be {_or_list(WINGS)}")
                    elif th["w"] != wing: errs.append(f"{tag}: id series {wing} vs thinker.w {th['w']}")
                    if len(str(th.get("i", ""))) > 3: errs.append(f"{tag}: initials longer than 3")
                    for l in ("it", "es"):
                        if not th.get("roles", {}).get(l): errs.append(f"{tag}: thinker.roles.{l} missing")
                    thinkers[t] = {"w": th.get("w")}
            per_t[t] = per_t.get(t, 0) + 1
            words = set(_norm(c.get("h", "")))
            for kt in titles:
                kw = set(_norm(kt))
                if words and kw and len(words & kw) / len(words) >= 0.7: errs.append(f"{tag}: title looks like a duplicate of '{kt}'")
            tr = c.get("tr", {})
            for l in ("it", "es"):
                a = tr.get(l)
                if not isinstance(a, list) or len(a) != 4 or not all(isinstance(x, str) and x for x in a): errs.append(f"{tag}: tr.{l} must be [h,b,d,src]")
            la = tr.get("la")
            if not isinstance(la, list) or not la or not la[0]: errs.append(f"{tag}: tr.la must be [title]")
            elif len(la[0].split()) > 14: errs.append(f"{tag}: Latin title longer than 14 words")
            if c.get("v") is True and not c.get("source_url"): errs.append(f"{tag}: v:true requires source_url")
            if "duo" in c:
                d = c["duo"]
                if not isinstance(d, dict) or d.get("th") not in TOP: errs.append(f"{tag}: duo.th invalid")
                else:
                    # a dialogue may cite cards that exist or arrive with this batch; a retired id is not a card
                    di = duo_ids(d); pool = known_ids | bids | {x.get("id") for x in batch if isinstance(x, dict)}
                    if not 2 <= len(di) <= 3 or len(set(di)) != len(di): errs.append(f"{tag}: duo.ids must list 2-3 distinct cards")
                    for x in di:
                        if x not in pool: errs.append(f"{tag}: duo references unknown card {x}")
                    if len({wing_of.get(x) for x in di if x in wing_of}) < 2: errs.append(f"{tag}: a dialogue needs at least two different wings")
                    if frozenset(di) in existing_duos: errs.append(f"{tag}: duo already exists")
                    for l in ("en", "it", "es"):
                        if not d.get("br", {}).get(l): errs.append(f"{tag}: duo.br.{l} missing")
            if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", str(c.get("added", ""))): errs.append(f"{tag}: added must be ISO 8601 UTC")
        for t, n in per_t.items():
            if n > 2: errs.append(f"batch: {n} cards for thinker {t} (max 2)")
        for t, n in per_top.items():
            if n > (6 if seed else 4): errs.append(f"batch: {n} cards tagged {t} (max {6 if seed else 4})")
        nd = sum(1 for c in batch if "duo" in c)
        wings = {w: sum(1 for c in batch if str(c.get("id", "")).startswith(w)) for w in WINGS}
        if len(batch) >= 8:
            if nd < 2: errs.append(f"batch: only {nd} dialogue(s), expected at least 2")
            if not seed and sum(1 for w in wings.values() if w) < 2: errs.append(f"batch: cards come from a single wing {wings}")
            if not seed and max(wings.values()) > len(batch) // 2: errs.append(f"batch: one wing holds more than half the batch {wings}")
        return Admission(errs, f"OK: {len(batch)} cards, {nd} dialogues, wings {wings}, topics {per_top}")

    def merge(self, batch, verified=None, note="", seed=False, now=None):
        """Bring a batch in, all or nothing. Raises CorpusError and changes nothing when the batch is not admitted
        or the result would not pass check(). Returns the run record. Call save() to write. Never edits an existing card."""
        admission = self.admit(batch, seed=seed)
        if admission.errors: raise CorpusError(admission.errors)
        batch = copy.deepcopy(batch)
        thinkers, cards, duos, runs = dict(self.thinkers), list(self.cards), list(self.duos), list(self.runs)
        batch_id = batch[0].get("batch") if batch else None
        sources = {}
        for c in batch:
            th = c.pop("thinker", None)
            if th and c["t"] not in thinkers:
                thinkers[c["t"]] = {"n": th["n"], "i": th["i"], "r": th["r"], "w": th["w"], "y": th["y"],
                                    "names": {k: v for k, v in th.get("names", {}).items() if v}, "roles": th.get("roles", {})}
            d = c.pop("duo", None)
            if d: duos.append({"ids": duo_ids(d), "th": d["th"], "br": d["br"]})
            if c.get("source_url"): sources[c["id"]] = c["source_url"]
            c.setdefault("v", False)
            cards.append(c)
        if verified is None: verified = sum(1 for c in batch if c.get("v"))
        now = now or datetime.datetime.now(datetime.timezone.utc)
        run = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "batch": batch_id, "by": "lyceum-curator",
               "ids": [c["id"] for c in batch], "verified": verified, "sources": sources, "note": note}
        runs.append(run)
        errs = Corpus(self.wings, self.topics, thinkers, cards, duos, runs, self.directory).check()
        if errs: raise CorpusError(errs)
        self.thinkers, self.cards, self.duos, self.runs = thinkers, cards, duos, runs
        return run

    def save(self):
        for name, obj in zip(WRITTEN, (self.thinkers, self.cards, self.duos, self.runs)):
            path = os.path.join(self.directory, name)
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=1)
            os.replace(path + ".tmp", path)

    # ---------- the corpus as the page sees it ----------
    def site_data(self):
        topics, thinkers, cards, duos = self.topics, self.thinkers, self.cards, self.duos
        TOPICS = [[k, topics["names"]["en"][k]] for k in topics["ids"]]
        THINKERS = {k: {x: t[x] for x in ("n", "i", "r", "w", "y")} for k, t in thinkers.items()}
        TNAME = {l: {k: t["names"][l] for k, t in thinkers.items() if t.get("names", {}).get(l)} for l in LANGS}
        TROLE = {l: {k: t["roles"][l] for k, t in thinkers.items() if t.get("roles", {}).get(l)} for l in LANGS}
        CARDS = [{k: c[k] for k in ("id", "t", "era", "src", "h", "b", "d", "tg", "v", "added") if k in c} for c in cards]
        L = {l: {c["id"]: c["tr"][l] for c in cards if c.get("tr", {}).get(l)} for l in LANGS}
        DUOS = [{"ids": duo_ids(d), "th": d["th"], "br": d["br"]} for d in duos]
        return (f"const TOPICS={_js(TOPICS)};const TOPN={_js(topics['names'])};const THINKERS={_js(THINKERS)};"
                f"const TNAME={_js(TNAME)};const TROLE={_js(TROLE)};const CARDS={_js(CARDS)};const L={_js(L)};const DUOS={_js(DUOS)};"
                f"const WINGS={_js(list(self.wing_ids))};const WINGN={_js(self.wings['names'])};")

    def counts(self):
        wings = {w: sum(1 for c in self.cards if c["id"][0] == w) for w in self.wing_ids}
        return (f"{len(self.cards)} cards {wings}, {len(self.thinkers)} thinkers, {len(self.duos)} dialogues, "
                f"{sum(1 for c in self.cards if c['v'])} verified")
