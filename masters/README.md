# Master data

The CSVs in this folder are the current baseline exported from `data/price_monitoring.sqlite3`. The baseline remains active until the requested `masters-2026-12-20.zip` is present in the Mac mini incoming folder and passes required-column validation.

The public data build and incoming wearable sync read these CSVs as the model, seller, and channel classification source. See `spec/observation-schema-v2.md` for required columns and the added optional wearable observation fields.
