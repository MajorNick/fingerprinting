# Reproduction notes

The only downloaded research input needed for this calculation is the **first 64 MiB** of the shuffled, de-identified [Phase 3 CSV described by Mozilla's research site](https://fingerprinting.study/download.html). The analysis counts equal values within disjoint blocks of rows. It makes no attempt to identify people or join the archive to outside records. No row-level data ships with this report.

## Check the collision counts

In an empty temporary directory on a system with Python 3.14 and curl, run the commands below. Copy the Python block to `count.py` in that same temporary directory. The script checks the exact prefix and header, reads only the first million complete rows and writes `collision-counts.csv`. Compare it byte for byte against the [provided counts](collision-counts.csv). Discard the temporary archive afterward. If the source changes, label the new input version and keep its results separate.

```bash
curl --fail --location --range 0-67108863 --max-filesize 67108864 \
  https://storage.googleapis.com/fingerprinting-aggregate-data/fingerprint_archive_anonymized_shuffled_Phase_3.csv.zst \
  --output phase-3-prefix.zst
python3 count.py
```

This is intentionally a prefix of a compressed stream. Reading it to the end as a complete Zstandard file would raise a truncation error. There are enough rows before that boundary. The `os` field defines subsets. The locale and the other two modeled columns are unused.

```python
from collections import Counter
from compression import zstd
from itertools import islice
from statistics import median
import csv, hashlib
from pathlib import Path

source = Path("phase-3-prefix.zst")
assert source.stat().st_size == 67108864
assert hashlib.sha256(source.read_bytes()).hexdigest() == "d617bda85808b839714bd80d8c5f62869e81c79567b066338564a70309e185a2"
with zstd.open(source,"rt",encoding="utf-8",newline="") as stream:
    reader = csv.reader(stream)
    header = next(reader)
    assert header[2] == "Phase 3-FPJSv2_Realistic"
    records = [(row[0],row[2]) for row in islice(reader,1_000_000)]
assert len(records) == 1_000_000 and all(len(v) == 40 for _,v in records)
print(Counter(os for os,v in records))
sizes = [100,1000,10000,100000]
with open("collision-counts.csv","w",newline="") as out:
    w = csv.writer(out,lineterminator="\n")
    w.writerow(["population","gallery_size","blocks","enrollments","distinct_in_galleries","singleton_enrollments","heldout_rows","heldout_hit_singleton","heldout_hit_any","distinct_pct","singleton_pct","heldout_hit_singleton_pct","heldout_hit_any_pct"])
    for pop in ["All","Android","WINNT","Darwin","Linux"]:
        values = [v for os,v in records if pop=="All" or pop==os]
        for n in sizes:
            blocks = len(values)//(2*n)
            if not blocks:
                continue
            distinct = unique = one = any_hit = 0
            block_hits = []
            for start in range(0,blocks*2*n,2*n):
                gallery = Counter(values[start:start+n])
                probes = values[start+n:start+2*n]
                distinct += len(gallery)
                unique += sum(c==1 for c in gallery.values())
                block_hits.append(sum(gallery[v]==1 for v in probes))
                one += block_hits[-1]
                any_hit += sum(v in gallery for v in probes)
            total = blocks*n
            row = [pop,n,blocks,total,distinct,unique,total,one,any_hit]+[f"{100*x/total:.5f}" for x in (distinct,unique,one,any_hit)]
            w.writerow(row)
            print(*row)
            if pop=="All":
                print("block hit percentages, min, median, max",
                      [100*f(block_hits)/n for f in (min, median, max)])
```

**Column definitions.** Each complete block has N enrolled rows followed by N held-out rows. Within one size and population each row is used at most once. For the four individual operating systems, discard the final incomplete block. Rows overlap across sizes and between the full population and its subsets. The four percentage columns use their corresponding total of enrollments or held-out rows, expressed on a 0–100 scale.

- `distinct_in_galleries` adds the number of distinct values within each pool. Under a hypothetical uniform, perfectly stable return to each enrollment, a rule given only that value can get at most one decision right per distinct value.
- `singleton_enrollments` counts enrollments whose value appears exactly once in that pool. This is the coverage of a rule that refuses ties, under the same hypothetical perfect repeat.
- `heldout_hit_singleton` counts held-out rows with exactly one corresponding reference. `heldout_hit_any` includes those plus rows with multiple candidates. The split concerns rows only. Physical-device identity is unknown.
- The cross-check grouped the same prefix by block and value in SQLite, using separate sums for the two halves. It reproduced all six counts and four percentages on all 18 rows. The cross-check used a second parser and did not use any visitor identity.

## Check the statistical thresholds

A strict one-sided exact bound can be checked without a special statistics package. Turn a return into an error when it is wrong or unknown. Under the boundary rate p, the probability of that many or fewer errors must be strictly less than the per-test significance level. Return errors use p = 0.1, new false links use p = 0.001. These are **fixed-sample** rules for independent trials within a cell. A missing, unverified trial needs the treatment in the [protocol](field-protocol.md).

```python
from decimal import Decimal, getcontext
getcontext().prec = 60

def lower_tail(n, errors, boundary):
    p = Decimal(boundary)
    term = (1-p)**n
    result = term
    for j in range(1, errors+1):
        term = term * (n-j+1) * p / (j * (1-p))
        result += term
    return result

for family, minimum_new, min_correct in [
    (1, 2995, 462), (5, 4603, 466), (20, 5989, 469), (80, 7375, 471)
]:
    alpha = Decimal("0.05") / family
    assert lower_tail(minimum_new, 0, "0.001") < alpha
    assert lower_tail(minimum_new-1, 0, "0.001") >= alpha
    assert lower_tail(500, 500-min_correct, "0.1") < alpha
    assert lower_tail(500, 501-min_correct, "0.1") >= alpha
    print(family, minimum_new, min_correct)
for n, errors in [(6636,1), (8403,2)]:
    assert lower_tail(n, errors, "0.001") < Decimal("0.01")
    assert lower_tail(n-1, errors, "0.001") >= Decimal("0.01")
for error_rate in ["0.08","0.06","0.05"]:
    print("One return condition, error rate and chance of passing",
          error_rate, lower_tail(500, 34, error_rate))
print("Minimum balanced design, 0.02% true U error rate",
      lower_tail(4605, 0, "0.0002"))
assert lower_tail(15000, 6, "0.001") < Decimal("0.01")
assert lower_tail(15000, 7, "0.001") >= Decimal("0.01")
print("Chance of passing the new-browser gate if the true rate is 0.02%",
      lower_tail(15000, 6, "0.0002"))
```

With zero errors in n trials, the one-sided upper bound is `1 − alpha^(1/n)`. With observed errors, invert the binomial tail in the code by bisection. Subtract the upper error bound from one to get the lower correct-return bound. Compare unrounded values. A joint claim uses a prespecified family of bounds, so increasing the number of sizes, time points or populations changes the cutoffs. [NIST exact binomial intervals](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) · [Bonferroni inequality](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm)
