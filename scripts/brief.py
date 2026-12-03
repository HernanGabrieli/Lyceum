#!/usr/bin/env python3
"""Print the curator brief: next ids, existing titles, thinkers, dialogues, candidates left and the limits in force.
The curator reads this instead of the five files under content/ (Corpus.brief in scripts/corpus.py).
usage: python3 scripts/brief.py
"""
import sys

from corpus import Corpus


def main():
    sys.stdout.write(Corpus.open().brief())


if __name__ == "__main__":
    main()
