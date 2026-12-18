# Sensor Monitor (simulated) - Task 01: Define Interfaces

Author: Piyush Vilas Keni
Intern ID: SWX-APP-2026-1BB66
Date: 17 December 2026

## What this project is

This is my work for Task 01 of the Embedded Systems Internship. The task was to define the interface for a virtual sensor: what fields a reading has, what units are used, and what happens when the data is bad. All the data is synthetic (made up). No passwords, real records or real systems were used.

## Where to look first

- `interface-spec.md` - the main deliverable, the interface specification
- `output/validation-results.csv` - my test cases with expected result, observed result and evidence
- `output/validation-log.txt` - the full log of the test run
- `output/working-output/accepted.csv` - the practice data after checking, with `unit` and `exceeds_threshold` added
- `output/working-output/rejected.csv` - readings that failed (empty for the practice data, because all 24 passed)
- `output/test-runs/` - results for each individual test, T01 to T12
- `src/validate_interface.py` - the Python script that does the checking and runs the tests
- `input/` - the original files, which I did not change
- `tests/` - small made-up CSV files I created for the tests

## What I did, step by step

1. Read the task brief, learning guide and checklist.
2. Looked at `practice-data.csv` and the data dictionary. There are 24 readings with 6 fields.
3. Wrote down my assumptions before changing anything, mainly the units, since the dictionary does not give them.
4. Wrote the interface specification.
5. Wrote a small Python script that checks every reading against the rules.
6. Made small test files for a normal case, empty or missing data, and rule-breaking data.
7. Ran everything and compared what I expected with what happened.

## How to run it again

You need Python 3 and nothing else. From this folder run:

```
python3 src/validate_interface.py
```

It rebuilds everything in the `output` folder. The last line should say `SUMMARY: 15/15 validation cases passed.`

## Results

- All 24 practice readings are valid.
- All 15 test cases passed.
- The JSON file and the CSV file contain the same 24 readings.
- The original input file was not changed (checked with a SHA-256 hash before and after).

## Decisions I made

- I used volts (V), milliamps (mA) and degrees Celsius because the dictionary gave no units.
- A reading is above its threshold only when the value is bigger. Equal does not count.
- Missing or wrong values are rejected and logged. I never fill them in.
- `sample_id` is kept as text.
- `status` is passed through as it is.

## Limitations

- The units, ranges and the threshold rule are my assumptions and should be checked against a real datasheet.
- Timestamp order and gaps are not checked, and only an upper limit is supported.
- The brief mentions `validation-template.csv`, but it was not in my files, so I made my own results file with expected, observed and evidence columns.
- I only tested with synthetic data, not real hardware.
