# Assessment analytics

## Endpoint

GET /api/v1/analytics/overview?days=30

The days parameter is an integer from 7 through 365; the default is 30. The report window is based on UTC calendar dates and includes the current UTC date. The response contains:

- window_days, start_date and end_date.
- total_assessments and the arithmetic average risk score for the selected period.
- high_critical_count, counting only records whose stored risk level is high or critical.
- risk_distribution, with low, guarded, high and critical counts.
- daily_trend, one point per date, including dates with no saved assessments.

An empty period returns zero totals and a null average score. Empty dates have a count of zero, a null average and zero high/critical items.

## Definitions and limitations

The endpoint reads persisted assessment records only. Daily averages use the saved integer screening score, not raw input conditions or a recomputed model. Risk-level distribution uses the stored risk_level field. The date window filters the stored UTC ISO timestamp.

This is descriptive reporting, not a forecast or probability model. It does not infer attendance, estimate crowd movement, determine safe capacity or validate whether a corrective action has been completed. Risk scores remain CRASE screening indicators and should not be used as the sole event go/no-go criterion.
