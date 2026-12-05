# Deployment

## Public demo

Use the public profile with a deterministic synthetic SQLite snapshot at `data/demo.db`. Docker builds this file in the image, then launches Streamlit without writes. The public profile ignores historical connection settings and uses only the fixed read-only demo file.

For a GitHub-backed Streamlit Community Cloud release, prepare the deterministic synthetic snapshot with the documented init command. Review the synthetic artifact before including it in the deployment repository or release source. Keep raw Olist data, historical databases, database dumps, local environment files, and credentials outside deployment artifacts. Configure `SUPPLYIQ_PROFILE=public` in the host environment and verify startup, filters, aggregate exports, and restart behavior. The exact hosting build and resource limits should be verified before release.

## Historical release

Keep PostgreSQL local as the primary historical workspace. A later hosted historical edition should use a permission-reviewed aggregate snapshot, source attribution, and a separate deployment profile with a read-only serving role. Review the dataset license and the aggregates for unnecessary disclosure before publication.

## Local PostgreSQL backup and restore

Run with a PostgreSQL 16 client and local socket authentication where configured. Before reloading historical data, write a private-format dump into an ignored directory and restore to a new scratch database.

```bash
umask 077
mkdir -p data/backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
pg_dump -Fc -d supplyiq -f "data/backups/supplyiq-${stamp}.dump"
createdb "supplyiq_restore_${stamp}"
pg_restore --exit-on-error -d "supplyiq_restore_${stamp}" "data/backups/supplyiq-${stamp}.dump"
psql -X -d "supplyiq_restore_${stamp}" -v ON_ERROR_STOP=1 -c \
  'SELECT (SELECT count(*) FROM orders) AS orders, (SELECT count(*) FROM order_items) AS items;'
```
