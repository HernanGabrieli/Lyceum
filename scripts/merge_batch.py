#!/usr/bin/env python3
"""Merge a validated batch into content/ (cards, thinkers, duos, runs) and rebuild dist/.
usage: python3 scripts/merge_batch.py content/batches/<batch>.json [--verified N] [--note "..."] [--seed]
Refuses a batch that validate_batch.py would reject, or whose result would not pass the corpus check,
or with which the page cannot be built: in all three cases content/ is left untouched. Never edits an existing card. The rules live in scripts/corpus.py (Corpus.merge).
Dialogues are stored as {"ids": [...], "th", "br"}; a legacy {a, v} shape is normalised.
"""
import json
import sys

from build import BuildError, build
from corpus import Corpus, CorpusError


def main():
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    seed = "--seed" in sys.argv
    batch = json.load(open(sys.argv[1], encoding="utf-8"))
    corpus = Corpus.open()
    admission = corpus.admit(batch, seed=seed)
    if admission.errors:
        print("\n".join(admission.errors)); print(f"\n{len(admission.errors)} error(s)")
        print("batch rejected; nothing merged"); sys.exit(1)
    print(admission.ok_line)
    verified = int(sys.argv[sys.argv.index("--verified")+1]) if "--verified" in sys.argv else None
    note = sys.argv[sys.argv.index("--note")+1] if "--note" in sys.argv else ""
    try:
        run = corpus.merge(batch, verified=verified, note=note, seed=seed)
    except CorpusError as e:
        print("\n".join(e.errors)); print("batch rejected by the corpus check; nothing merged"); sys.exit(1)
    try:
        print(build(corpus=corpus))                       # the page is built from the merged corpus first...
    except BuildError as e:
        print(e); print("the page cannot be built; nothing merged: fix site/ first"); sys.exit(1)
    corpus.save()                                         # ...and content/ is written only when it could be
    print(f"merged batch {run['batch']}: {len(batch)} cards, {run['verified']} verified; total {len(corpus.cards)} cards")


if __name__ == "__main__":
    main()
