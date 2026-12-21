# Before-and-after alert analysis

Baseline run: `main-50k-baseline`; comparison run: `main-60k-volume`.

Total alerts: **191 → 220** (+29; 15.18%).

| Rule | Before | After | Change |
|---|---:|---:|---:|
| dormant_reactivation | 16 | 12 | -4 |
| pass_through | 41 | 41 | +0 |
| structuring | 21 | 21 | +0 |
| velocity | 113 | 146 | +33 |

## Transaction and data checks

Raw rows: 50375 → 60375; clean rows: 49875 → 59875.
Dataset identical: **False**.
Data-quality violations: 778 → 781.

## Configuration changes

No configuration differences recorded.

## Customer and reference-data profile

Segment customers: `{'corporate': 200, 'retail': 1422, 'sme': 378}` → `{'corporate': 200, 'retail': 1422, 'sme': 378}`.
Country customers: `{'CZ': 334, 'DE': 350, 'FR': 346, 'GB': 326, 'PL': 312, 'US': 332}` → `{'CZ': 334, 'DE': 350, 'FR': 346, 'GB': 326, 'PL': 312, 'US': 332}`.
Risk-category customers: `{'high': 82, 'low': 1441, 'medium': 477}` → `{'high': 82, 'low': 1441, 'medium': 477}`.
Snapshot profile: `{'country_weights': {'CZ': 0.16666666666666666, 'DE': 0.16666666666666666, 'FR': 0.16666666666666666, 'GB': 0.16666666666666666, 'PL': 0.16666666666666666, 'US': 0.16666666666666666}, 'risk_category_weights': {'high': 0.05, 'low': 0.7, 'medium': 0.25}, 'segment_weights': {'corporate': 0.1, 'retail': 0.7, 'sme': 0.2}, 'version': 'synthetic-reference-v1'}` → `{'country_weights': {'CZ': 0.16666666666666666, 'DE': 0.16666666666666666, 'FR': 0.16666666666666666, 'GB': 0.16666666666666666, 'PL': 0.16666666666666666, 'US': 0.16666666666666666}, 'risk_category_weights': {'high': 0.05, 'low': 0.7, 'medium': 0.25}, 'segment_weights': {'corporate': 0.1, 'retail': 0.7, 'sme': 0.2}, 'version': 'synthetic-reference-v1'}`.
Alerts by segment: `{'corporate': 21, 'retail': 129, 'sme': 41}` → `{'corporate': 24, 'retail': 150, 'sme': 46}`.
Alerts by country: `{'CZ': 26, 'DE': 25, 'FR': 35, 'GB': 29, 'PL': 32, 'US': 44}` → `{'CZ': 33, 'DE': 28, 'FR': 42, 'GB': 33, 'PL': 37, 'US': 47}`.
Alerts by risk_category: `{'low': 143, 'medium': 38, 'high': 10}` → `{'low': 161, 'medium': 48, 'high': 11}`.
Clean transactions by segment: `{'corporate': 5397, 'retail': 35435, 'sme': 9043}` → `{'corporate': 6454, 'retail': 42587, 'sme': 10834}`.
Clean transactions by country: `{'CZ': 7417, 'DE': 10643, 'FR': 6882, 'GB': 8966, 'PL': 7173, 'US': 8794}` → `{'CZ': 9007, 'DE': 12457, 'FR': 8528, 'GB': 10524, 'PL': 8805, 'US': 10554}`.
Clean transactions by risk_category: `{'high': 2700, 'low': 36970, 'medium': 10205}` → `{'high': 3116, 'low': 44190, 'medium': 12569}`.

Data-quality violations by check:
- `account_opened_after_first_transaction`: 27 → 30
- `duplicate_transaction_ids`: 100 → 100
- `future_dated_transactions`: 50 → 50
- `missing_or_zero_amount`: 150 → 150
- `negative_credit_amount`: 100 → 100
- `nonstandard_currency`: 251 → 251
- `orphan_transactions`: 100 → 100

## Evidence gaps

- Not available: blacklist/reference-list version history.
- Not available: risk scoring model version history.
- Not available: external feed and production batch logs.
- Not available: confirmation that a repository change was deployed to production.
