#!/usr/bin/env python3
"""Load every active recovery manifest with cross-pack identity checks."""
from __future__ import annotations

from pathlib import Path

import recovery_build_verify
import recovery_failure_verify
import recovery_verify

ROOT = Path(__file__).resolve().parent
LOADERS = (
    recovery_verify.load_fixtures,
    recovery_build_verify.load_fixtures,
    recovery_failure_verify.load_fixtures,
)
EXPECTED_IDS = (
    *recovery_verify.EXPECTED_IDS,
    *recovery_build_verify.EXPECTED_IDS,
    *recovery_failure_verify.EXPECTED_IDS,
)


def load_scenarios(root: Path = ROOT) -> list[dict]:
    scenarios = []
    for loader in LOADERS:
        _, document = loader(root)
        scenarios.extend(document["scenarios"])
    ids = [scenario["id"] for scenario in scenarios]
    recovery_verify.require(len(ids) == len(set(ids)), "duplicate recovery scenario ID across manifests")
    return scenarios


def self_test() -> None:
    global LOADERS
    scenarios = load_scenarios()
    ids = [scenario["id"] for scenario in scenarios]
    recovery_verify.require(
        ids == list(EXPECTED_IDS),
        f"active recovery scenario inventory differs: {ids}",
    )
    original = LOADERS
    try:
        duplicate = scenarios[0]
        distinct = scenarios[len(recovery_verify.EXPECTED_IDS)]
        LOADERS = (
            lambda root: ({}, {"scenarios": [duplicate]}),
            lambda root: ({}, {"scenarios": [distinct]}),
            lambda root: ({}, {"scenarios": [duplicate]}),
        )
        try:
            load_scenarios()
        except recovery_verify.FixtureError as exc:
            recovery_verify.require("duplicate recovery scenario ID" in str(exc), "wrong duplicate-ID error")
        else:
            raise recovery_verify.FixtureError("duplicate scenario ID passed")
    finally:
        LOADERS = original


if __name__ == "__main__":
    self_test()
    print(f"{len(EXPECTED_IDS)} active recovery scenarios load with unique IDs")
