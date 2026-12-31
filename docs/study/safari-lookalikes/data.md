# Reproduce the Safari comparisons

[Interactive report](../../../output/safari-lookalikes.html) · [Study results](results.md) · [Primary procedure](protocol.md) · [Follow-up procedure](private-starts/protocol.md)

Run from the project root with Python 3.12 or later. Rebuilding needs no network or account.

```sh
python3 -m ops.safari_lookalikes
python3 -m ops.safari_lookalikes --private
python3 -m ops.safari_lookalikes --html > output/safari-lookalikes.html
python3 -m unittest tests.test_safari_lookalikes
```

The first command reads the original eight pairs. The second reads the separate private-start follow-up. The report opens from disk. The **Study** selector switches schedules and resets the region, version and marker filters. The active rule selects the groups required to agree. Select a pair number to see all six comparisons.

The separate display comparison in the HTML uses the current study and filters. Its first number uses the four-group rule. To reproduce the second number with both phones present, take each three-group outcome and replace only the cases labeled **both** with the corresponding four-group outcome. Count unique correct decisions over all returns. With the correct start removed, there is only one candidate and display cannot break a tie. The wrong-link counts are therefore the four-group and three-group agreements with the other phone alone. This exploratory calculation does not affect any exact-rule totals.

## Visit and comparison files

Each schedule row fixes two catalog models and a listed iOS major release. The first letter in a visit identifies the model within that pair. For normal starts, `an` and `bn` are the original visits, and `ap` and `bp` their fresh private returns. For private starts, `a1` and `b1` are the original private visits, and `a2` and `b2` their fresh private returns. Each check used native Safari. Different allocations of the same model need not represent the same hardware.

The reader checks both schedule digests and maps the two sets of visit labels onto the same four positions internally. Each complete pair requires six distinct comparison rows from the [pair query](../../../ops/lab-codes/pair.sql). The earlier visit is first, so the comparison between A’s return and B’s start appears in that order. Agreement is symmetric. Comparing A’s return to the later B start is an offline stress test, outside the field benchmark that requires all references to exist before a live query.

* **reported_ios** is the version shown by Live. Reported versions can differ within one listed major release.
* **marker** records whether the common test cookie was absent and writable, present or unverified. The operator checked native teardown separately. The marker cannot identify the phone.
* **address** and **operator** record whether the Cloudflare-observed public address and network operator agreed. No raw addresses or tag values are exported.
* **elapsed_s** comes from the two server acceptance times. Six elapsed times must yield one consistent ordering of four visits.
* **drawing** in the visit file records the opt-in. In comparisons, it is a group flag like the others. The allowed comparison flags are same, diff and unpaired. A skipped drawing always yields unpaired. The reader rejects inconsistent triangles, such as A agreeing with B and B agreeing with C while A differs from C.
* **session_ended** and **tickets_cleared** are operator confirmations. Each pair required termination of both sessions and scoped removal of the test tickets. Active deletion does not erase Cloudflare recovery history.

The summary’s four ratios are shown as agreement count followed by available comparisons. `controls` compares each return with its own start. `other_alone` compares each return with the other start. `start_pairs` and `return_pairs` compare the two phones at the same step. The two-reference outcomes require both comparisons. `same_flags` counts identical agreement patterns among complete queries. `separators` counts the sets of groups that differed between candidates. A difference can help or hurt depending on which candidate matched.
