# Data model and definitions

The Google Sheet stays the source of truth. The backend reads it, cleans it, and exposes
JSON. Writes are limited to adding new rows (equipment records, audit log, accounts); existing cells are never edited or deleted.

## Sources
| Sheet tab | Used for |
|---|---|
| `MONITORING_REPORT` | The job register: client, order, report, value, document checkboxes |
| `MONITORING INV PLN GRUP` | Invoice tracker, PLN group |
| Retail invoice tab | Invoice tracker, retail clients |

## Equipment spreadsheet (separate file, `SPREADSHEET_ID_ALAT`)
| Tab | Used for |
|---|---|
| `Kalibrasi` | Instrument calibration. Due date = last calibration + validity months |
| `Tera Ditmet` | Tera records. Status from the `Berlaku s.d` date |

Status is recalculated by the app from the dates (window `warn_days` = 30 in `mapping.toml`): negative days = expired, 0-30 = due soon, otherwise OK. A row with missing dates shows "DATA TIDAK LENGKAP", never a guessed status. A renewal is a **new row**; the record with the latest due date per instrument (name, or type + device for Tera) is the current one and older rows are kept as history.

**Adding a record** fills the first free row under the last row that has data, so numbered placeholder rows are used rather than skipped. It also writes the sheet's own formulas (due date, days left, status) so the sheet's `Dashboard` tab keeps working. Text is stored as typed and never as a formula; if the target row already has data, the app refuses and changes nothing. Only editors and admins can add; every addition is written to `_AUDIT`.

Not used: the IWO tabs and the sheet's own pivot `Dashboard` tab (it only covers part of the job list). Tab and column names are configured in `backend/app/mapping.toml`.

## Tabs created by the app
| Tab | Purpose |
|---|---|
| `_USERS` | Accounts: username, password hash, role, active |
| `_AUDIT` | One row per write: time (UTC), user, action, tab, detail |

Both are hidden. Right-click a tab > **Hidden sheets** to show them.

## Cleaning rules
| Field | Rule |
|---|---|
| Header row | Found by column names, not by position |
| Placeholder rows | Rows without a job name are skipped |
| Money | Numbers, `Rp13.000.000,00` and `Rp25,994,150` all parse. Unknown stays empty, never 0 |
| Dates | Sheet date numbers and `dd/mm/yyyy` text parse. Free text ("November") is kept as text and excluded from trends |
| Client names | Uppercased, `PT` removed, spelling variants merged via `[client_aliases]` |
| Checkboxes | TRUE = done, FALSE = not done, empty = blank (unknown) |

## Figures
| Figure | Definition |
|---|---|
| Jobs | Rows with a job name |
| Known job value | Sum of filled `Nilai Pekerjaan`. A minimum, not revenue; coverage is shown beside it |
| Invoice items / fees | Rows and `Fee Exclude` sums from the two invoice tabs |
| Jobs per month | Grouped by report date (`Tgl Report`) |
| Document progress | Counts of done / not done / blank per document column |
| Invoice report number | Looked up from the job register through the order number |
| Repeated order numbers | Order numbers appearing on more than one job, surfaced as a data-quality check |

## Known data limitations
- Many jobs have no value, so value totals and monthly value are lower bounds.
- Some jobs have no report date and are listed separately instead of being charted.
- A FALSE checkbox may mean "not required"; the sheet does not distinguish it.

## Abbreviations
BA Berita Acara · BAST Berita Acara Serah Terima · BAPP Berita Acara Pemeriksaan Pekerjaan · BAPK Berita Acara Permintaan Keterangan · COA Certificate of Analysis · ROA Report of Analysis · SPK Surat Perintah Kerja · PO Purchase Order · SP3 Surat Perintah Pelaksanaan Pekerjaan · SPH Surat Penawaran Harga · SO Service Order
