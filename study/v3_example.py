"""Independent fabricated panels for the offline reduced-evidence comparison."""

from dataclasses import replace

from .comparison_example import (_handle, _panel, _reading, _slot, _wave,
                                 example_inputs as v2_inputs)
from .types import FitPair, Reference


def _safari_challenge(panel):
    """Relabel only the fabricated challenge schedule and evaluator's trials."""
    wave, split, pool, queries, trials = panel
    rows = (replace(row, platform="iOS Safari") if row.split == split else row
            for row in wave.manifest.rows)
    trials = tuple(replace(trial, platform="iOS Safari") for trial in trials)
    return _wave(rows, wave.record_ids), split, pool, queries, trials


def example_inputs():
    pairs, refs, tuning, identical, new = v2_inputs()

    # In V2, each singleton occurs in exactly 1% of the fitting pool. Add a
    # separate fitting unit so the three-state model sees uncommon agreements
    # too. Never learn weights from a tuning observation or a challenge.
    anchor = _slot("fit", 1000, "normal")
    returned = _slot("fit", 1000, "normal", "same")
    extra = {row.visit_id: _handle(row) for row in (anchor, returned)}

    def enlarged(wave):
        return _wave((*wave.manifest.rows, anchor, returned), {**wave.record_ids, **extra})

    def same_fit(panel):
        wave, *data = panel
        return enlarged(wave), *data

    fitting = enlarged(pairs[0].wave)
    pairs = [replace(pair, wave=fitting) for pair in pairs]
    pairs.append(FitPair(fitting, _handle(returned), _reading(1000)))
    refs = (*refs, Reference(_handle(anchor), _reading(1000)))

    def twins(unit, **difference):
        first, second = _reading(unit), _reading(unit, **difference)
        return _panel(fitting, "challenge", {unit: ("normal", first), unit + 1: ("normal", second)},
                      {(unit, "same"): first, (unit + 1, "same"): second})

    stress = {
        "display_only": twins(500, display=501),
        "drawing_only": twins(600, canvas=601),
        "identical": same_fit(identical),
        "never_enrolled": same_fit(new),
        "new_display_only": _panel(fitting, "challenge", {700: ("normal", _reading(700))},
                                   {(701, None): _reading(700, display=701)}),
        "private_changes": _panel(
            fitting, "challenge",
            {800: ("normal", _reading(800)), 801: ("private", _reading(801))},
            {(800, "same"): _reading(800, display=802, canvas=802),
             (801, "same"): _reading(801, canvas=803)},
        ),
    }
    challenges = {name: _safari_challenge(panel) for name, panel in stress.items()}
    return pairs, refs, same_fit(tuning), challenges
