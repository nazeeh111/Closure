import hashlib
import io
from zipfile import ZipFile

import pytest

from experiments import arctic_inputs as inputs


def test_archive_verifies_all_files_and_never_extracts_unrelated_names():
    name = "TR169_2020095000000.SAO"
    content = b"sample"
    expected = {name: {"blob": hashlib.sha1(b"blob 6\0" + content).hexdigest(), "bytes": 6}}

    def archive(paths):
        f = io.BytesIO()
        with ZipFile(f, "w") as z:
            for k, b in paths.items():
                z.writestr(k, b)
        return f.getvalue()

    key = "rev/data/" + name
    assert inputs._read_bundle(archive({key: content, "../outside": b"ignore"}), expected) == {
        name: content
    }
    for wrong in [
        {key: b"xxxxxx"},
        {key: b"x"},
        {"other": content},
        {key: content, "rev2/data/" + name: content},
    ]:
        with pytest.raises(ValueError):
            inputs._read_bundle(archive(wrong), expected)
