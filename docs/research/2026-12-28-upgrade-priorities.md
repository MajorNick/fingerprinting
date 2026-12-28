# What would improve private browser recognition?

**28 December 2026 · Research recommendation**

Start with [paper 04, §§3.5–3.6](https://research.mozilla.org/files/2026/11/large-Scale_measurement_and_real-world_mitigation_of_web_browser_fingerprinting_in_the_wild_extended_version.pdf#page=6). Measure how much each observation adds when the others are already known. Extend the paper’s test of uniqueness to ask whether that observation also survives a fresh private session. Keep the [approved design](../superpowers/specs/2026-12-27-browser-recognition-design.md) as the baseline. The changes below are proposals for a separately reviewed, consented study.

## Where the current evidence runs out

I compared the first private return with its own enrollment in each of 40 [cloud sequences](../study/cloud-pilot/visits.csv). A timeout stays in the denominator. The two starting modes combine observed address conditions. The rows are exploratory and were selected after inspecting the data.

| Require exact agreement on | Normal → private | Private → fresh private | Combined |
| --- | ---: | ---: | ---: |
| All five groups | 10/20 | 11/20 | 52.5% |
| Four basic groups, excluding drawing | 11/20 | 18/20 | 72.5% |
| Environment, hardware and region | 18/20 | 18/20 | 90% |
| Environment and region only | 20/20 | 18/20 | 95% |

Of the 16 possible fixed subsets with at least three groups, none exceeded 90% agreement in both columns. The last row uses only two broad groups and falls outside the study rules. These figures establish how often the original enrollment could survive an equality check. They say nothing about how many other candidates would survive.

**Two kinds of failure need different experiments.**

- **One device changes.** Seven of eight Safari normal starts changed both display and drawing on their first private return. Two Firefox normal starts changed hardware. Even resolving all seven Safari cases alone would bring the four-group normal arm to just 18/20. Two Windows private starts lost all readings. Those failures alone cap first-return agreement in that arm at 90%. The [pilot exceptions](../study/cloud-pilot/results.md#exceptions-worth-investigating) describe version confounding and the shared timeout.
- **Two devices look the same.** A [Galaxy S24 and S26](../study/device-results.md#separate-comparison-of-similar-phones) agreed on all five groups. If both are enrolled, these observations give the same score to each. If only one is enrolled, the other could receive a confident wrong link. Test both directions. One pair illustrates the failure without estimating its frequency.

## What to test first

1. **Measure collection failures separately.** Distinguish a module load timeout from an unavailable reading. Test whether optional drawing work can fail while preserving completed basic readings under the same deadline. Keep failed attempts in the results.
2. **Find which components actually change.** The [collector](../../web/measure.ts) combines dimensions and color depth in one token, and touch and processor count in another. A group mismatch hides which component changed. In a new consented diagnostic arm, compare these components separately with short-lived study keys. Keep related components together when scoring. A split can preserve partial information when something changes. It cannot separate phones that agree on every component.
3. **Measure the cost of each improvement.** On the same independently labeled visits, compare the baseline with each change in isolation. Count genuine returns recovered, additional lookalikes admitted, wrong winners, ties, unknowns and false links on new browsers. Show results by platform and pool size. Keep drawing optional. In the [pilot](../study/cloud-pilot/results.md#which-groups-changed), it changed on 30/32 Safari returns. Test display and drawing together for correlated errors.
4. **Use [#35, Fellegi–Sunter](https://www.gov.uk/government/publications/joined-up-data-in-government-the-future-of-data-linking-methods/quality-assessment-in-data-linkage) as the first model.** Estimate how frequently each pattern occurs for the same device and for different devices. Require a minimum score and a lead over the runner-up. Return unknown on ties. At the [planned 100 fitting enrollments](field-protocol.md#4-expand-only-after-the-pilot-works), the [current 1% rule](../../study/weighted.py#L36) classifies even a value seen once as common. Its uncommon bucket has no fitting examples. Compare a simple agreement/disagreement model first. Test rarity weights when enough independent observations support both categories.

### What could add genuinely new evidence?

The [current environment group](../../web/measure.ts#L20) contains platform and vendor. A low-cost candidate for a separate consented experiment is the browser family and major version as reported by the browser itself. The approved study reserves browser and OS labels for evaluation. Keep that baseline intact and never feed the operator’s inventory into a model. An exposed major version may distinguish some otherwise similar enrollments. It can also change after an update and offers no separation between two phones reporting the same version.

Test each candidate on pairs the baseline confuses. A useful result separates additional different devices **and** keeps genuine returns together across private sessions, network changes and updates. Check that result on held-out devices, then repeat against the full pool. When two enrollments remain indistinguishable, return unknown. A user-confirmed step can support a later fraud decision, but it cannot count as a successful pre-login recognition.

## Which results from other papers transfer?

[Predictive-FP, #02, Table 5](https://www.cs.uic.edu/~polakis/papers/lin_imc26.pdf#page=9) reports 94.37% consistency over six months. Roughly 6.45 million returning accounts shared 1.23 million distinct stable values. Test its ideas about predictable changes after collecting verified 1-, 7- and 30-day returns. The key question is whether a plausible change still points to the correct enrollment among all candidates.

[LearnedFP, #03, Table 3](https://www.xlin.online/papers/learnedfp-ccs26.pdf#page=8) found that treating an exact canvas match as mandatory discarded useful candidates. Its best listed combined configuration achieved 58.3% correct links in that experiment. The population and error definitions differ from ours. Neither paper establishes our target.

## Next decision

Run the [independent field pilot](field-protocol.md#2-run-the-60-unit-pilot) with 40 verified enrollments and 20 genuinely new units, plus a separate lookalike panel. Have the coordinator verify the same physical browser and actual network change independently. Keep codes, labels, IP and mode out of the score. The cloud run had eight observed address changes, all on Windows, and no controlled network switch. Its retained flags cannot reconstruct a searchable pool.

Before scaling, count how many enrollments have identical inputs. If 10% or more of the relevant enrollments are indistinguishable from another candidate, a rule that abstains on those ties cannot exceed 90% for equally represented returns, even with perfect repeatability. At that point the product needs independent evidence or a narrower claim. Preserve unknown for ambiguous cases.

The pilot can reject weak approaches. Qualification requires a separate blind test of **over 90% correct in each of four conditions** and **under 0.1% of new browsers linked to anyone** at each claimed pool size and time gap. Keep recognition off pending that evidence.
