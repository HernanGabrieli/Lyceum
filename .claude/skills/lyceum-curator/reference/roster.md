# Roster of candidate thinkers

The roster is data: `content/roster.json` lists the candidates (wing, group, name, the work to start from) and the dialogue suggestions. `python3 scripts/brief.py` prints the candidates that are not in the corpus yet, so this file no longer keeps "already in corpus" lists that go stale.

- Use the brief's list so the same names do not come back run after run. A thinker already in the corpus may receive at most one additional card per run, for an idea they do not have yet.
- The work in brackets is where to start; verify every one before setting `v:true`. Entries that say "verify a written source first" need a written source before use.
- A candidate leaves the brief by itself once a card of theirs is merged: nothing to edit here after a run.
- To extend the roster, add entries to `content/roster.json`: `w` = wing id, `g` = group label (free text), `name`, `work`. Dialogue ideas go in its `dialogues` list.
- Wings: Valley (`v`) = builders, investors and business theorists, 20th century to today. Ancients (`a`) = before 1900. Masters (`m`) = attitude, habits, selling and persuasion, 1900 to today.
