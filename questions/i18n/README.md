# Catalog translations

- `ms.json`, `id.json`: the catalog's text in Malay and Indonesian, laid over the English catalog
  by the app (format: `../README.md`, "Translations").
- `translations.csv`: the same text as a sheet for a translator or native speaker, one row per
  English text, in the columns of the shared translation workflow. Re-generate it after any
  change to the English or the overlays:
  `.venv/Scripts/python -m statsapp_pipeline sheet` (from `pipeline/`).
- A returned sheet is checked, then written into `ms.json` / `id.json`, with
  `.venv/Scripts/python -m statsapp_pipeline sheet-import <returned.csv> [--write]`.

The steps for a review, and the prompt to send with this sheet and the app's own sheet, are in
`app/docs/TRANSLATIONS.md` ("Native-speaker review") in the app repository.

## Names from the data

Names that come from the publishers' files (occupations and their tasks, countries, religions,
languages, fields of study, causes of death, ...) are translated once each in `data_terms.csv`
(`en`, `ms`, `id`, `datasets`). `python -m statsapp_pipeline data-terms` rewrites it from the built
data and keeps every translation already there; `questions` reports how many are missing. Where
each dataset keeps its names is `TEXT_PATHS` in `pipeline/statsapp_pipeline/data_i18n.py`.

**The owner's Indonesian sheet (APP_RULES §5.2):** `data_terms_id_owner.csv` lists every name with
where it appears and its current Indonesian; `data-terms` rewrites it. Put corrections in the
Indonesian column (leave the English alone), then `python -m statsapp_pipeline data-terms-import
<file>` checks them (unknown English, emptied cells, lost full stops) and `--write` saves them.
