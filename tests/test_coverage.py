"""coverage.json: which maytapi_doc.json endpoints this SDK wraps (read by web-template/scripts/docs-sync).

Every method listed there must exist on the sync client, the async client and the request builder.
"""

import json
from pathlib import Path

import pytest

from maytapi import Maytapi
from maytapi._core import Endpoints
from maytapi.async_client import AsyncMaytapi

COV = json.loads((Path(__file__).resolve().parent.parent / "coverage.json").read_text(encoding="utf-8"))


def _names(v):
    return v if isinstance(v, list) else [v]


METHODS = sorted({m for v in [*COV["endpoints"].values(), *COV["messageTypes"].values()] for m in _names(v)})


@pytest.mark.parametrize("name", METHODS)
def test_method_exists(name):
    for cls in (Maytapi, AsyncMaytapi, Endpoints):
        assert callable(getattr(cls, name, None)), f"{cls.__name__}.{name} missing"


def test_each_key_in_one_place():
    keys = [*COV["endpoints"], *COV["skip"], *COV["pending"]]
    assert len(keys) == len(set(keys))
    types = [*COV["messageTypes"], *COV["skipTypes"], *COV["pendingTypes"]]
    assert len(types) == len(set(types))
