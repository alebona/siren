"""
Check that the package to publish is this extension plus the pro/ folder:
every other file has to be the one compiled here, except the ones that Siren
Pro adds its own commands, texts and licence to.

    python scripts/check_package.py siren.vsix
"""
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# vsce renames some files, and rewrites the links of the README.
JOINED = ("package.json", "package.nls", "l10n/", "media/SIREN.md", "LICENSE", "readme.md")


def problems(package):
    with zipfile.ZipFile(package) as vsix:
        names = [n[len("extension/"):] for n in vsix.namelist() if n.startswith("extension/")]
        for name in names:
            if name.startswith("pro/") or name.startswith(JOINED):
                continue
            here = os.path.join(HERE, "CHANGELOG.md" if name == "changelog.md" else name)
            if not os.path.isfile(here):
                yield "%s isn't in this repository" % name
                continue
            with open(here, "rb") as f:
                if f.read() != vsix.read("extension/" + name):
                    yield "%s is different here" % name
        manifest = json.loads(vsix.read("extension/package.json").decode("utf-8"))
    with open(os.path.join(HERE, "package.json"), "rb") as f:
        ours = json.loads(f.read().decode("utf-8"))
    for field in ("name", "publisher", "version", "main"):
        if manifest[field] != ours[field]:
            yield "package.json: %s is %s" % (field, manifest[field])
    if "pro/out/extension.js" not in names:
        yield "there is no Siren Pro in it"


if __name__ == "__main__":
    found = list(problems(sys.argv[1]))
    print("\n".join(found) or "The package is this extension plus Siren Pro.")
    sys.exit(bool(found))
