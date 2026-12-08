from hashlib import sha256 as checksum

import pytest

from src.analytics.export import sha256, write_json


def test_sha256_and_no_overwrite(tmp_path):
    file = tmp_path / "data.json"
    write_json(file, {"count": 3})
    assert sha256(file) == checksum(file.read_bytes()).hexdigest()
    with pytest.raises(FileExistsError):
        write_json(file, {"count": 4})
