#!/usr/bin/env python3
"""Validate a curator batch (JSON array of card documents, see .claude/skills/lyceum-curator/SKILL.md)
against the current content/ before merging. The rules live in scripts/corpus.py (Corpus.admit).
usage: python3 scripts/validate_batch.py content/batches/<batch>.json [--seed]
Exit 0 = valid; 1 = errors, one per line.
--seed: a lane-launch batch (one wing only, topic cap 6) — only for opening a new wing.
Wings: v = Valley, a = Ancients, m = Masters. A card id starts with its thinker's wing letter.
"""
import json
import sys

from corpus import Corpus


def main():
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    batch = json.load(open(sys.argv[1], encoding="utf-8"))
    admission = Corpus.open().admit(batch, seed="--seed" in sys.argv)
    if admission.errors: print("\n".join(admission.errors)); print(f"\n{len(admission.errors)} error(s)"); sys.exit(1)
    print(admission.ok_line)


if __name__ == "__main__":
    main()
