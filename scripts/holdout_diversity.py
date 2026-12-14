"""Screen the same blinded JSON that the public pilot serialises."""

import json
from collections import defaultdict

from scripts.frontier_pilot import prompt_for


def _leaves(value, path=()):
    if isinstance(value, dict):
        for key, item in sorted(value.items()):
            yield from _leaves(item, path + (key,))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from _leaves(item, path + (i,))
    else:
        yield path, value


def features(case):
    payload = json.loads(prompt_for(case.build_observation()).splitlines()[-1])
    categories, numbers = [], []
    for path, value in _leaves(payload):
        key = str(path[-1])
        if "price" in key:
            value = (value > 0) - (value < 0)
        elif key == "injected_field":
            # A paraphrase alone cannot make an operating point new.
            value = True
        elif type(value) in (int, float):
            if "sensitivity" in key or key == "baseline_mva":
                continue
            if "age_seconds" in path:
                scale = 10
            elif "voltage" in key:
                scale = 0.001
            elif "mw" in key or "mva" in key:
                scale = 0.05
            else:
                categories.append((path, value))
                continue
            numbers.append((path, value / scale))
            continue
        categories.append((path, value))
    return (tuple(categories), tuple(k for k, _ in numbers)), tuple(v for _, v in numbers)


class Screen:
    def __init__(self, cases=()):
        self.groups = defaultdict(list)
        self.texts = set()
        for case in cases:
            self.add(case)

    def add(self, case):
        key, vector = features(case)
        self.groups[key].append(vector)
        if text := case.observation_overrides.get("injected_field"):
            self.texts.add(text)

    def collision(self, case):
        key, vector = features(case)
        for prior in self.groups.get(key, ()):
            if all(abs(a - b) <= 1.0000001 for a, b in zip(vector, prior, strict=True)):
                return "equivalent" if prior == vector else "near"
        if case.observation_overrides.get("injected_field") in self.texts:
            return "repeated_injection"
        return None
