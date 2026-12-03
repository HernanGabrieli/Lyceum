#!/usr/bin/env python3
"""Build dist/index.html from site/index.template.html + content/*.json.
Fails on referential errors (unknown thinker, unknown topic, wing/id mismatch,
dialogue pointing to a missing card); the rules live in scripts/corpus.py.
usage: python3 scripts/build.py [--out dist/index.html]
"""
import hashlib
import os
import shutil
import sys

from corpus import ROOT, Corpus


class BuildError(Exception):
    pass


def build(out=None, corpus=None):
    """Write the page and its PWA files; return the one-line summary. Raises BuildError with the reasons, before writing anything.
    corpus: build from this Corpus instead of content/ on disk (merge_batch.py builds the merged corpus before saving it)."""
    out = out or os.path.join(ROOT, "dist", "index.html")
    corpus = corpus or Corpus.open()
    errs = corpus.check()
    if errs: raise BuildError("\n".join(errs))
    html = open(os.path.join(ROOT, "site", "index.template.html"), encoding="utf-8").read()
    progress = open(os.path.join(ROOT, "site", "progress.js"), encoding="utf-8").read()
    # the page stays one file: the data block and the progress module are pasted where the template marks them
    for mark, text in (("/*__LYCEUM_DATA__*/", corpus.site_data()), ("/*__LYCEUM_PROGRESS__*/", progress)):
        if mark not in html: raise BuildError("template placeholder missing")
        html = html.replace(mark, text)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8").write(html)
    # PWA files: manifest, icons, and the service worker stamped with a content hash so each deploy refreshes the cache
    pwa = os.path.join(ROOT, "site", "pwa"); outdir = os.path.dirname(out)
    if os.path.isdir(pwa):
        for name in os.listdir(pwa):
            src = os.path.join(pwa, name); dst = os.path.join(outdir, name)
            if os.path.isdir(src): shutil.copytree(src, dst, dirs_exist_ok=True)
            elif name == "sw.js":
                ver = hashlib.sha256(html.encode("utf-8")).hexdigest()[:12]
                open(dst, "w", encoding="utf-8").write(open(src, encoding="utf-8").read().replace("__VERSION__", ver))
            else: shutil.copyfile(src, dst)
    return f"built {out}: {corpus.counts()}"


def main():
    out = sys.argv[sys.argv.index("--out")+1] if "--out" in sys.argv else None
    try:
        print(build(out))
    except BuildError as e:
        print(e); sys.exit(1)


if __name__ == "__main__":
    main()
