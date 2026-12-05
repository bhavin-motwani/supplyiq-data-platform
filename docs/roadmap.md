# Roadmap

## Completed — Phase 1 data reliability and analytical consistency

- Preserve PostgreSQL as the primary historical workspace and retain both SQLite snapshots and all raw CSVs.
- Add explicit demo initialization, read-only app startup, and a separate synthetic public profile.
- Share order and seller populations across dashboard, API, SQL, and downloads.
- Reconcile source and published counts, validate timestamps and relationships, and record ingestion attempts.
- Exercise snapshot rollback and metric consistency on SQLite and PostgreSQL 16. Verify the historical backup by restoring into a separate database.

The original PostgreSQL 16 snapshot retained 99,441 orders and 112,650 items with all seven original checks passing. The backup restored with the same counts, and the full Olist reload in the separate restored database passed all 13 expanded checks. The public demo passed a Streamlit smoke test across all eight pages. Docker and hosted deployment still need verification.

## Next — Public release readiness

- Measure read latency and memory for historical and public profiles. Push remaining dashboard aggregations into SQL where measurements justify it.
- Add hosted startup, browser, restart, and concurrent-user checks. Confirm dependency reproducibility and publish the synthetic edition within the zero-budget constraint.
- Prepare a license-reviewed historical aggregate artifact with attribution, disclosure review, and repeatable generation.

## Later — Analytical depth

- Add delivery percentiles, label coverage and seller scorecards.
- Extend product and customer analysis with cohort windows and order-grain payment reconciliation.
- Improve forecast backtesting, delay label availability, and calibration before presenting model outputs as decision support.

## Completed — Phase 2 dimensional warehouse and business analytics

- Integrate nine historical files in typed staging and publish five fact tables and seven dimensions with transactional reconciliation.
- Add 27 PostgreSQL business analyses, scoped customer and payment dashboard analytics, delivery percentiles and seller-to-customer geographic lanes.
- Preserve the legacy app snapshot and backup path. Gate the local warehouse pages on compatibility with the Phase 1 snapshot.
- Verify all 27 analyses on the full historical dataset and measure four targeted PostgreSQL indexes with before/after plans. Document the schema, grains, dictionary, SQL and measured results.

The warehouse was published to local PostgreSQL after validation in a restored copy. The original 99,441 orders and 112,650 items matched their pre-publication row fingerprints. The warehouse recorded 49 passing validation and informational entries.

## Completed — Phase 4 enterprise dashboard

- Organize all ten historical and eight public reports into Business Intelligence, Advanced Analytics and Platform workspaces.
- Add executive KPIs, interactive logistics and business charts, baseline comparisons, inventory scenarios, and readable observability.
- Reuse the historical warehouse and standardized KPI policies. Bound query caches, retain explicit model evaluation, and verify aggregate-only public exports.
- Capture the historical Executive Overview and Logistics Analytics in Chrome. Verify the historical row counts and test both profiles.

## Intentionally skipped — Phases 3 and 5

- **Phase 3 — Advanced machine learning.** Retain the existing experimental classifier and forecast baseline.
- **Phase 5 — Conversational AI Copilot.** Retain automated KPI briefs and the existing optional external summary. Ollama integration is out of scope.

Public deployment is the next phase.

## Version control preparation

Record the verified historical model comparison, add source attribution, and include architecture and Chrome screenshots. Keep raw data, credentials and local artifacts outside Git before public deployment.
