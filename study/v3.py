"""Compare eight fixed policies offline on fabricated observations only."""

import argparse
import json

from .comparison import evaluate, fit_policies, seal
from .metrics import CASES
from .v3_example import example_inputs


def example() -> dict:
    """Illustrative floors are fixed before evaluation and have no field calibration."""
    pairs, references, tuning, challenges = example_inputs()
    policies = fit_policies(pairs, references, minimum=10., gap=1., include_core=True)

    def panel(data):
        wave, split, pool, queries, trials = data
        frozen = seal(policies, pool, queries)
        return evaluate(frozen, wave, trials, split=split)

    return dict(synthetic=True, verdict="unqualified", fit_size=len(references),
                evaluation=panel(tuning),
                stress={name: panel(data) for name, data in challenges.items()})


def aggregate_count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid aggregate count")
    return value


def coverage(panel):
    """Keep only the fixed counts needed to explain the synthetic denominators."""
    cases = panel["cases"]
    returns = [cases[key] for key in CASES if key != "U"]
    unseen = cases["U"]

    def total(field):
        return sum(aggregate_count(row[field]) for row in returns)

    def disposition(field):
        return sum(aggregate_count(row["dispositions"].get(field, 0)) for row in returns)

    planned, attempted, eligible = total("planned"), total("attempted"), total("valid")
    declined, unverified = disposition("declined"), disposition("unverified")
    decisions, failed = total("scoreable"), disposition("collection_failed")
    new = aggregate_count(unseen["valid"])
    new_failed = aggregate_count(unseen["dispositions"].get("collection_failed", 0))
    if attempted + declined > planned or eligible + unverified > attempted or new_failed > new:
        raise ValueError("Inconsistent query coverage")
    # Scoreable includes abstentions. Separate failed collections from missing decisions.
    missing = aggregate_count(eligible - failed - decisions)
    return dict(planned=planned, attempted=attempted, eligible=eligible, with_decision=decisions,
                declined=declined, unverified=unverified, collection_failed=failed,
                missing_decision=missing, unseen=new, unseen_collection_failed=new_failed)


def _summary(report):
    main, stress = report["evaluation"], report["stress"]
    floors = main["weighted"]
    counts = coverage(main)
    print("Synthetic, unqualified comparison. These examples cannot establish field accuracy.")
    print(f'Fit pool {report["fit_size"]}   Tuning pool {main["pool_size"]}   '
          f'Illustrative score floor {floors["minimum"]:g}   Gap floor {floors["gap"]:g}')
    print(f'{counts["planned"]} planned returns, {counts["attempted"]} attempted. '
          f'Excluding {counts["declined"]} declined and {counts["unverified"]} unverified leaves '
          f'{counts["eligible"]} eligible returns, {counts["with_decision"]} with decisions.')
    print(f'Unknowns include {counts["collection_failed"]} failed collection and '
          f'{counts["missing_decision"]} missing decision among returns, plus '
          f'{counts["unseen_collection_failed"]} failed collection among {counts["unseen"]} new queries.')
    print("Tuning gains and losses compare correct returns with exact_no_canvas.")
    print(f'{"Policy":23} {"Correct":>7} {"Wrong":>5} {"Unknown returns":>15} '
          f'{"False links":>11} {"Unknown new":>11} {"Gains":>5} {"Losses":>6}')
    for name, result in main["variants"].items():
        counts = result["observed"]
        changes = main["paired"].get(f"{name}_vs_exact_no_canvas", {})
        print(f'{name:23} {counts["correct"]:7} {counts["wrong"]:5} {counts["return_unknown"]:15} '
              f'{counts["false_links"]:11} {counts["u_unknown"]:11} '
              f'{changes.get("gained", 0):5} {changes.get("lost", 0):6}')
    print("\nSeparate challenges. First three columns count ties on two returns per panel.")
    print("Last two count false links on one new browser per panel.")
    print(f'{"Policy":23} {"Display only":>12} {"Drawing only":>12} {"Identical":>9} '
          f'{"New twin":>8} {"New display":>11}')
    for name in main["variants"]:
        ties = [stress[key]["variants"][name]["unknown_reasons"].get("tie", 0)
                for key in ("display_only", "drawing_only", "identical")]
        links = [stress[key]["variants"][name]["observed"]["false_links"]
                 for key in ("never_enrolled", "new_display_only")]
        print(f'{name:23} {ties[0]:12} {ties[1]:12} {ties[2]:9} {links[0]:8} {links[1]:11}')

    private = stress["private_changes"]
    returns = sum(private["cases"][case]["valid"] for case in ("N-S", "P-S"))
    print("\nSimulated iOS Safari private returns with distinct three-group readings.")
    print("Both drawings change. Only the normal start also has a display change.")
    print("Each comparison uses the same method with four groups as the baseline.")
    for method in ("two_state", "three_state"):
        core = method + "_core"
        correct = private["variants"][core]["observed"]["correct"]
        changes = private["paired"][f"{core}_vs_{method}_no_canvas"]
        print(f'{core:23} {correct}/{returns} correct   '
              f'{changes["gained"]} gained   {changes["lost"]} lost')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--summary", action="store_true", help="Print short aggregate tables")
    args = parser.parse_args()
    report = example()
    if args.summary:
        _summary(report)
    else:
        print(json.dumps(report))


if __name__ == "__main__":
    main()
