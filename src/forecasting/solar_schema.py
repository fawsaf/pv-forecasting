"""Schema definitions for MaStR solar PV CSV imports.

This module defines the approved schema contract for the
``add-data-import-validation`` change (Task 1.1). It contains schema/format
definitions only; it does not implement CSV import, validation, or merging.
"""

# Authoritative required columns for structural schema validation.
# A batch is structurally invalid if any required column is missing.
REQUIRED_COLUMNS = [
    "MaStR-Nr. der Einheit",
    "Inbetriebnahmedatum der Einheit",
    "Nettonennleistung der Einheit",
    "Bundesland",
    "Postleitzahl",
    "Energieträger",
]

# Important optional columns named by project decision. These must be preserved.
# They are not the only columns to preserve.
IMPORTANT_OPTIONAL_COLUMNS = [
    "Gemeindeschlüssel",
    "Gemeinde",
    "Landkreis",
    "Betriebs-Status",
    "Bruttoleistung der Einheit",
]

# All additional CSV columns (beyond required columns, including the important
# optional columns above and any other export columns) must be preserved.
PRESERVE_ADDITIONAL_COLUMNS = True

# Observed MaStR CSV export format facts (from read-only inspection of the
# initial four NRW batches). These constants describe the observed source
# format; they are not by themselves an import implementation.
OBSERVED_CSV_ENCODING = "utf-8-sig"
OBSERVED_CSV_DELIMITER = ";"
OBSERVED_COMMISSIONING_DATE_FORMAT = "M/D/YYYY"
OBSERVED_DECIMAL_SEPARATOR = ","
