# Legacy importer

The legacy importer was removed. Current imports go through
`parse_batch` and are split into batches of at most 50 rows.
