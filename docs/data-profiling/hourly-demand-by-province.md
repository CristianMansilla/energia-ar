# CAMMESA — Hourly Electricity Demand by Province

## 1. Dataset Overview

| Property | Value |
|---|---|
| Source | CAMMESA |
| Source file | Demanda Horaria por Provincia.xlsx |
| Worksheet | Demanda por Provincia |
| Source layer | Bronze |
| File format | XLSX |
| Header row | 4 |
| Declared rows | 33,604 |
| Declared columns | 32 |
| Valid data rows | 33,600 |
| Effective columns | 31 |
| Provincial series | 22 |
| Temporal granularity | Hourly |
| Start date | 2023-01-01 |
| End date | 2026-10-31 |
| Distinct dates | 1,400 |

## 2. Data Structure

The source dataset uses a wide-format structure, where each row represents an hourly observation and each province is represented by an individual column.

The dataset contains:

- Eight temporal and calendar attributes.
- Twenty-two provincial demand columns.
- One reported total demand column.
- One unnamed and empty trailing column (AF).

## 3. Data Quality Assessment

| Quality dimension | Validation | Result |
|---|---|---|
| Completeness | Missing demand values | 0 |
| Uniqueness | Duplicate date/hour combinations | 0 |
| Validity | Non-numeric demand values | 0 |
| Validity | Negative demand values | 0 |
| Validity | Unexpected data rows | 0 |
| Completeness | Empty data rows | 0 |
| Temporal consistency | Observations per hour | 1,400 |
| Structural quality | Unnamed columns | 1 |
| Structural quality | Non-empty values in unnamed columns | 0 |
| Consistency | Reported totals checked | 33,600 |
| Consistency | Matching totals | 33,600 |
| Consistency | Mismatched totals | 0 |
| Consistency | Skipped totals | 0 |
| Consistency | Maximum reported difference | 0.0000000000 |

The total demand consistency check uses an absolute tolerance of 0.01.

## 4. Identified Structural Anomaly

Column AF is included in the declared worksheet dimensions but contains no header or data values within the profiled data range.

This column must be excluded from the transformation process. Future source files containing unexpected values in unnamed columns must be flagged for validation.

The original Bronze file must remain unchanged.

## 5. Transformation Strategy

The dataset will be transformed from wide format to long format.

Each transformed provincial observation will represent a single province, reporting date and hour.

Expected provincial observations:

33,600 hourly observations × 22 provinces = 739,200 records.

The reported total must not be treated as a province. It will be retained in the original source and used for reconciliation purposes.

Source hour values range from 1 to 24. Their interval semantics must be confirmed before converting them into timestamps.

Measurement units must also be confirmed before defining the final database column names.

## 6. Proposed Data Quality Rules

- Reporting date must be valid.
- Reporting hour must be between 1 and 24.
- Province must reference a valid geographical entity.
- Demand must be numeric and non-negative.
- Demand must not be null.
- Province, reporting date and hour must be unique.
- Provincial demand totals must reconcile with the reported total.
- Unexpected structural changes must be detected before ingestion.

## 7. Reproducibility

The dataset profile can be reproduced from the project root using:

`uv run --locked python scripts/profile_hourly_demand.py`

## 8. Conclusion

The profiled dataset satisfies the evaluated structural, completeness, uniqueness, validity and consistency checks.

It is suitable for the next modeling and transformation stage, subject to confirmation of measurement units and hourly interval semantics.