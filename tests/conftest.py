"""Shared helpers. A thirty-day run takes a few seconds, so each test process keeps the runs that it made.

Every fuzz test draws new cases each time it runs. A failure prints the smallest case that still fails: keep it as a
plain test. `--hypothesis-seed=N` makes a run repeatable, and `FUZZ=10` in the environment makes it ten times as long.
"""

import os
from collections.abc import Callable
from functools import cache
from pathlib import Path

import pytest
from hypothesis import HealthCheck, settings

from lab_world.branches import branch
from lab_world.session import Market

DEPTH = int(os.environ.get("FUZZ", "1"))
settings.register_profile(
    "fuzz",
    max_examples=40 * DEPTH,
    deadline=None,
    derandomize=False,  # said here, because on a build server the library would draw the same cases every time
    suppress_health_check=list(HealthCheck),
)
settings.load_profile("fuzz")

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
