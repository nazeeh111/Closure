"""Check actual sample identity before using two recordings as separate inputs."""

from pathlib import Path


def _payload(path):
    p = Path(path)
    if p.is_dir():
        return p / "signal.sigmf-data"
    if p.suffix not in {".sigmf-meta", ".sigmf-data"}:
        raise ValueError("expected SigMF pair or bundle directory")
    return p.with_suffix(".sigmf-data")


def separate(first, second):
    """Reject aliases, hard links and exact copies. Distinct bytes cannot prove independence."""
    a, b = _payload(first), _payload(second)
    if not a.is_file() or not b.is_file():
        raise ValueError("missing SigMF sample file")
    if a.samefile(b):
        raise ValueError("use separate SigMF sample files")
    if a.stat().st_size != b.stat().st_size:
        return
    with a.open("rb") as x, b.open("rb") as y:
        while True:
            left, right = x.read(1 << 20), y.read(1 << 20)
            if left != right:
                return
            if not left:
                raise ValueError("use separate recordings, identical sample payloads")
