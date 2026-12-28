"""Shared helpers. A thirty-day run takes a few seconds, so each test process keeps the runs that it made."""

from collections.abc import Callable
from functools import cache
from pathlib import Path

import pytest

from lab_world.branches import branch
from lab_world.session import Market

Runs = Callable[[str], Market]


@pytest.fixture(scope="session")
def runs(tmp_path_factory: pytest.TempPathFactory) -> Runs:
    """`runs("C")` is branch C after thirty days, `runs("C lively")` the same with the small traders awake."""

    @cache
    def one(name: str) -> Market:
        letter, _, mood = name.partition(" ")
        folder: Path = tmp_path_factory.mktemp("market")
        return Market(folder).configure(branch(letter, lively=mood == "lively")).run(30)

    return one


@pytest.fixture
def market(tmp_path: Path) -> Market:
    return Market(tmp_path)
