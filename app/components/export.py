"""Export Excel (un onglet par table) et CSV des résultats (Membre 6)."""
from io import BytesIO

import pandas as pd


def vers_excel(tables: dict[str, pd.DataFrame]) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for nom, df in tables.items():
            df.to_excel(w, sheet_name=nom[:31], index=False)
    return buf.getvalue()


def vers_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")
