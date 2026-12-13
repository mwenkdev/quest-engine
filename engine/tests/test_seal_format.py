# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Fixed example for the sealing format (spec section 10.3).

``fixtures/seal_example.json`` is also read by the in-game Phase 0 test, so
the Python and Lua sides are checked against the same data. The reference
code below follows the spec step by step; ``SpoilerProtection`` (Phase 2)
must reproduce the same blob.
"""

import json
import math
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "seal_example.json"

EXAMPLE_DATA = {
    "text": "Café — “it’s working”",
    "filler": "The quick brown fox jumps over the lazy dog. 0123456789 " * 8,
    "nested": {"list": [1, 2, 3], "flag": True, "nothing": None},
}


def _keystream(label: str, length: int) -> list[int]:
    h = 7
    for b in label.encode("ascii"):
        h = (h * 31 + b) % 2147483647
    h = h or 1
    shifts = []
    for _ in range(length):
        h = (h * 16807) % 2147483647
        shifts.append(h % 256)
    return shifts


def _seal(data: object, campaign_id: str, path: str) -> str:
    plain = json.dumps(
        data, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("ascii")
    shifts = _keystream(f"{campaign_id}:{path}", len(plain))
    return bytes((p + s) % 256 for p, s in zip(plain, shifts)).hex()


def _unseal(blob: str, campaign_id: str, path: str) -> object:
    raw = bytes.fromhex(blob)
    shifts = _keystream(f"{campaign_id}:{path}", len(raw))
    return json.loads(bytes((c - s) % 256 for c, s in zip(raw, shifts)))


def test_fixture_blob_matches_spec_algorithm():
    example = json.loads(FIXTURE.read_text())
    assert (
        _seal(EXAMPLE_DATA, example["campaign_id"], example["path"])
        == example["blob"]
    )


def test_fixture_unseals_to_example_data():
    example = json.loads(FIXTURE.read_text())
    assert (
        _unseal(example["blob"], example["campaign_id"], example["path"])
        == EXAMPLE_DATA
    )
    assert json.loads(bytes.fromhex(example["plaintext_hex"])) == EXAMPLE_DATA


def test_unseal_formula_works_when_modulo_keeps_the_sign():
    """Kahlua's % appears to truncate, like math.fmod, so never go negative."""
    example = json.loads(FIXTURE.read_text())
    raw = bytes.fromhex(example["blob"])
    shifts = _keystream(f"{example['campaign_id']}:{example['path']}", len(raw))
    plain = [int(math.fmod(c + 256 - s, 256)) for c, s in zip(raw, shifts)]
    assert bytes(plain).hex() == example["plaintext_hex"]


def test_fixture_does_not_contain_readable_text():
    assert "working" not in FIXTURE.read_text()
