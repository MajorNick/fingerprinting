# Reading the Safari V3 evidence

[Original schedule](schedule.csv) · [Visit flags](visits.csv) · [Session notes](sessions.csv) · [Operator protocol](protocol.md)

Keep the six original cases separate from the [two additional iOS 17 cases](exploratory/schedule.csv). The follow-up has its own [visit flags](exploratory/visits.csv) and [sessions](exploratory/sessions.csv). The dashboard switches between these sets. The total at the top applies to the selected study. Filters below it change the rows and comparisons.

Each case has three **planned** rows. The first row reports availability at the start. The other two compare each private return with that same original visit. Repeated observations within a booking share their start. The second observation cannot provide another independent trial. A separate booking of the same model may reuse hardware.

| Column | Meaning |
| --- | --- |
| case, step, mode | The schedule label, position and intended browser mode. A row with no accepted visit is a missed slot. |
| native, prior_closed | Operator observation of native browser and closure of any prior private context. The normal start needs no private teardown. An unverified closure cannot qualify a sequence. |
| accepted | The Worker recorded a redemption with evidence, quality and consent. A blocked setup supplies no readings. |
| elapsed_s, timing | Gap from the original accepted start, measured by the Worker. The study starts at 300 seconds. A shared ticket window rules out a gap of 900 seconds or more for this release. |
| marker | Fresh, present or unverified at the current visit. It never supplies the device label. The fresh-start filter applies only to the first row. |
| address, operator | Same, different or unverified edge evidence compared with the start. A blank indicates no comparison. An equal operator does not prove an equal IP. |
| environment, display, hardware, region, drawing | The original five groups. A comparison is same, diff, unpaired or a missing-reading status. Missing visits use missing. |
| resolution, depth | The two parts of display. Resolution compares the reported width and height sorted as a pair. Depth compares reported color depth. Neither column contains numeric device readings. |
| continuous, ended, cleared | Operator confirmation of an uninterrupted allocation, session closure and no active study data. The continuity flag does not identify a physical unit across bookings. |

## Read the denominators

- **Planned** counts each scheduled return, including a blocked setup. The group agreement bars use this denominator. Solid green denotes agreement, plain gray denotes a difference and stripes denote missing evidence.
- **Verified** requires the correct timing, native browser and private tab closure, and continuity in one allocation. This eligibility check is separate from marker status.
- **Complete** requires all seven comparisons to be available. Component agreement is descriptive. The two parts of display do not count as extra votes.
- **Observed IP** uses only returns with an actual address comparison. A return never submitted is absent from this denominator. A changed IP was never requested in this wave. Follow [the network procedure](../v3-network.md) for a separately controlled experiment.

## Regenerate from the project root

```sh
python3 -m unittest tests.test_v3_safari
python3 -m ops.v3_safari
python3 -m ops.v3_safari --html > output/v3-safari.html
```

The reader checks each schedule checksum, allowed labels, visit order, timing, group consistency and cleanup. It excludes the free-text operator notes from the self-contained HTML. The JSON keeps the follow-up under `exploratory`. These logs cannot reconstruct visitors, generate tickets or rerun the offline recognition experiment.
