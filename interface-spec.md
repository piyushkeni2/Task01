# Virtual Sensor Interface Specification

Author: Piyush Vilas Keni
Intern ID: SWX-APP-2026-1BB66
Date: 17 December 2026
Project: Sensor Monitor (simulated), Task 01 - Define Interfaces

All data in this project is made-up (synthetic) practice data. No real customer or personal data is used.

## 1. What this document is about

In this project a virtual sensor sends readings to a monitoring program. This document explains the rules for that handoff: what each reading contains, what units are used, which values are allowed, and what happens when a reading is wrong.

I only cover the reading itself (the input) and the checked reading that comes out (the output). Alarms, storage and how the data travels are not part of this task.

## 2. How the data comes in

Readings come in as a CSV file (like `input/practice-data.csv`) or as a JSON file (like `input/mock-input.json`). Both have the same fields. I checked that the two supplied files hold the same 24 records, so either one can be used.

## 3. The six fields

Every reading must have all six fields. The names must be written exactly like this, in lowercase.

1. `sample_id` - a label like `SAMPLE-0001`. It is always `SAMPLE-` followed by 4 digits, and it must not repeat in the same file. I keep it as text, not as a number.
2. `timestamp` - the date and time in UTC, written like `2026-01-01T08:00:00Z`. The `Z` at the end is required.
3. `sensor` - which sensor made the reading. It must be `voltage`, `current` or `temperature`.
4. `value` - the measured number.
5. `threshold` - the limit for that reading, in the same unit as `value`.
6. `status` - a label that must be `open`, `pending` or `closed`.

## 4. Units and allowed ranges

- voltage: volts (V), allowed from 0 to 100
- current: milliamps (mA), allowed from 0 to 100
- temperature: degrees Celsius (degC), allowed from -40 to 125

The range applies to both `value` and `threshold`. All the practice data fits inside these ranges.

## 5. What the output looks like

The six original fields are copied through exactly as they came in. Two things are added:

- `unit` - the unit for that sensor (V, mA or degC)
- `exceeds_threshold` - `true` if `value` is bigger than `threshold`, otherwise `false`

Example for SAMPLE-0003:

```
SAMPLE-0003,2026-01-01T10:00:00Z,temperature,71,56,pending,degC,true
```

## 6. What happens when data is wrong

The main rule I followed is: never guess. If something is missing or wrong, the reading is rejected and written to a separate file with a reason. I do not fill in blanks or fix numbers quietly. One bad reading does not stop the good ones.

Problems that reject the whole file:

- `E_EMPTY_INPUT` - the file is empty, or has a header but no readings
- `E_BAD_HEADER` - the header is not exactly the six field names

Problems that reject only that one reading:

- `E_MISSING_VALUE` - a field is blank or missing
- `E_EXTRA_FIELDS` - the row has more columns than the header
- `E_BAD_SAMPLE_ID` - the id is not in the `SAMPLE-0000` style
- `E_DUPLICATE_ID` - the same id was already used in the file
- `E_BAD_TIMESTAMP` - the time is not in the required format, or is not a real date
- `E_UNKNOWN_SENSOR` - the sensor name is not one of the three allowed
- `E_NOT_NUMERIC` - `value` or `threshold` is not a proper number
- `E_RANGE_VALUE` - `value` is outside the allowed range
- `E_RANGE_THRESHOLD` - `threshold` is outside the allowed range
- `E_BAD_STATUS` - the status is not open, pending or closed

After a run, the result is one of three: OK (everything accepted), PARTIAL (some accepted, some rejected) or REJECTED (the whole file was refused).

## 7. Result on the practice data

All 24 readings in `practice-data.csv` passed and none were rejected. Of those, 13 are above their threshold and 11 are not. There are 8 voltage, 7 current and 9 temperature readings.

## 8. How I tested it

I ran 15 test cases: normal data, empty or missing data, rules being broken, and a few consistency checks. For each one I wrote down what I expected and what actually happened. All 15 passed. The details are in `output/validation-results.csv` and `output/validation-log.txt`.

## 9. Assumptions

- A1: The data dictionary does not give any units. I chose volts, milliamps and degrees Celsius, and the ranges above, because they fit the data and make sense for a sensor. These should be confirmed if a real datasheet exists.
- A2: "Exceeds" means `value` is strictly bigger than `threshold`. If they are equal, it does not count.
- A3: The dictionary does not explain what open, pending and closed mean, so I just pass `status` through without using it.
- A4: I do not check the order of timestamps or gaps between them.

## 10. Limitations

- The units and ranges are my own assumptions.
- Only an upper limit is supported. A real sensor might also need a lower limit.
- Readings are checked one by one. There are no checks between different sensors.
- Only CSV is run through the checker. JSON was only compared with the CSV (test T13).
- It was tested with made-up data only, not with real hardware.
