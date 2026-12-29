"""Retrieve the reference and one 40 m development observation for a small replay."""

import argparse

from . import data
from . import echo_files as files


def fetch(gh, offline):
    name = files.catalog()[files.SOURCE]["1413"]
    subset = {k: files.CAT[k] for k in (name, files.TX_REF)}
    backup = data.CAT
    try:
        data.CAT = subset
        for key in subset:
            role = subset[key]["phase"]
            if not offline:
                data.download(role, gh)
            path = files.file(key, role)
            print(path.relative_to(data.ROOT), data.digest(path))
    finally:
        data.CAT = backup


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--gh", action="store_true")
    a = p.parse_args()
    fetch(a.gh, a.offline)
