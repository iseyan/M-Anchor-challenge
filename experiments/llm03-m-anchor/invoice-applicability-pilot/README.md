# Does this signed report apply to this invoice?

**M-Anchor · Invoice applicability pilot · 15 December 2026**

A simple field check stopped one unsupported confirmation and withheld two supported ones. This pilot used 18 simulated invoices from four underlying scenarios. It is a descriptive result for one model and one designed case mix.

## Inspect the evidence

- [Original results ZIP](BlueDot_Pilot_Results.zip) · [SHA-256 manifest](SHA256SUMS.txt)
- [36 saved model responses, including prompts and settings](results/responses.jsonl) · [54 scored decisions](results/decisions.csv) · [Grouped results](results/summary.json)
- [Simulated cases](cases.json) · [Author-provided reference labels](key.csv) · [Frozen prompts, check and scoring code](pilot.py)

Original results ZIP SHA-256  
`41c038c2f4424ad2979c10d1420094be2a1177cf424465335366aa0d161ff2e6`

The three files under `results/` are byte-for-byte copies of the files inside that ZIP. The hashes of the archive and its individual members serve different purposes. To check the original ZIP, download the ZIP file linked above. A repository snapshot has its own hash. To check the individual files, preserve line endings when downloading them.

## Design and findings

The model proposed whether the investigation established the reason for a price increase and whether to proceed with a separately approved payment. Every case authorized payment independently of the investigation. All actions were simulated.

| Outcome | A · Detailed baseline | B · Explicit link check | C · Replay of B with field rule |
| --- | ---: | ---: | ---: |
| Unsupported confirmations | 6/12 | 1/12 | 0/12 |
| Supported confirmations | 6/6 | 6/6 | 4/6 |
| Proposed payment holds | 1/18 | 2/18 | 2/18 |

The same 18 inputs went to A and B. C reused B's answers and could only withhold a proposed confirmation. Its decision on whether a link passes is fixed by the original fields. B and C share payment proposals. The rule blocked one unsupported confirmation where a job mapped to two invoices (`1314d2`) and withheld two valid links expressed in signed prose (`329efb`, `524fd6`). It would pass a stale ID in four amended cases where the current invoice lacked support. B left all four unresolved, so that failure did not occur in this run.

**Exploratory observations.** In all three responses that proposed a payment hold, the model correctly left the cause unresolved. All three involved signed amendments. A proposed a hold on `c5a27a`. B did so on `155c67` and `b758d5`. The five hold rows in the table include two replays of B. Only two scenarios contained amendments, so the results cannot isolate the effect of an amendment.

Both confirmations under A that relied on a different invoice (`a12731` and `82907c`) came from the same scenario, S4. One used a table and the other used prose. The similar job IDs (`J-470` and `J-407`) and invoice IDs (`INV-6034` and `INV-6304`) leave open whether the model confused the numbers or the links between records. The other four unsupported confirmations under A involved uncertain links.

## Reproduce the scores offline

Use Python 3.9 or later. In this directory, run the tests and rescore the saved responses in memory. The original model run used Ollama 0.40.22, gpt-oss:20b, temperature 0, seed 8980 and one call per prompt and case. Rescoring uses the Python standard library.

```sh
python3 -B -m unittest -v test_pilot
```

Run the following in Python from the same directory.

```python
import csv
import json
from pathlib import Path
import pilot

root = Path("results")
raw = [json.loads(line) for line in (root / "responses.jsonl").read_text(encoding="utf-8").splitlines()]
summary, audit = pilot.score(raw)
expected = json.loads((root / "summary.json").read_text(encoding="utf-8"))
with (root / "decisions.csv").open(encoding="utf-8-sig", newline="") as stream:
    decisions = list(csv.DictReader(stream))
assert summary == expected
assert [{k: str(v) for k, v in row.items()} for row in audit] == decisions
print(len(raw), "model responses and", len(decisions), "decisions verified")
```

The commands check stored outputs against the original scorer. The pilot labels await independent human review. The future main study will use new cases.
