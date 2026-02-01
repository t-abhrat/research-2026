#!/usr/bin/env python3
"""
Visualize state-of-the-art lower bounds for classical two-color Ramsey numbers R(k,l).

Data source: Table Ia in "Small Ramsey Numbers" (Radziszowski, DS1, latest PDF).
The script downloads the PDF, attempts to extract Table Ia, and plots lower bounds.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import ssl
import urllib.request
from datetime import datetime
from typing import Dict, List, Optional, Tuple


PDF_URL = "https://www.combinatorics.org/ojs/index.php/eljc/article/download/DS1/pdf/"
DEFAULT_PDF_PATH = os.path.join("data", "DS1.pdf")
DEFAULT_PNG_PATH = "ramsey_lower_bounds.png"
DEFAULT_CSV_PATH = "ramsey_lower_bounds.csv"


def _build_ssl_context(verify: bool, ca_bundle: Optional[str]) -> ssl.SSLContext:
    if not verify:
        return ssl._create_unverified_context()
    if ca_bundle:
        return ssl.create_default_context(cafile=ca_bundle)
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def download_pdf(
    pdf_url: str, pdf_path: str, verify_ssl: bool, ca_bundle: Optional[str]
) -> None:
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    if os.path.exists(pdf_path):
        return
    context = _build_ssl_context(verify_ssl, ca_bundle)
    try:
        with urllib.request.urlopen(pdf_url, context=context) as resp, open(
            pdf_path, "wb"
        ) as f:
            f.write(resp.read())
    except urllib.error.URLError as exc:
        if verify_ssl and "CERTIFICATE_VERIFY_FAILED" in str(exc):
            raise RuntimeError(
                "SSL verification failed. Try one of:\n"
                "  1) Install certifi: python3 -m pip install certifi\n"
                "  2) Provide a CA bundle: --ca-bundle /path/to/cacert.pem\n"
                "  3) Bypass verification (not recommended): --insecure"
            ) from exc
        raise


def _parse_cell_lower_bound(cell: str) -> Optional[int]:
    nums = re.findall(r"\d+", cell)
    if not nums:
        return None
    return int(nums[0])


def _parse_table_df(
    df: List[List[str]],
) -> Tuple[List[int], List[int], Dict[Tuple[int, int], int]]:
    header_row_idx = None
    header_cols: Dict[int, int] = {}
    for i, row in enumerate(df):
        row_nums = [int(n) for cell in row for n in re.findall(r"\d+", cell)]
        if 3 in row_nums and 15 in row_nums and len(row_nums) >= 10:
            for j, cell in enumerate(row):
                nums = re.findall(r"\d+", cell)
                if not nums:
                    continue
                v = int(nums[0])
                if 3 <= v <= 15:
                    header_cols[v] = j
            if len(header_cols) >= 10:
                header_row_idx = i
                break

    if header_row_idx is None or not header_cols:
        raise ValueError("Could not locate header row for l-values in extracted table.")

    bounds: Dict[Tuple[int, int], int] = {}
    ks: List[int] = []
    ls = sorted(header_cols.keys())

    for row in df[header_row_idx + 1 :]:
        if not row:
            continue
        k_nums = re.findall(r"\d+", row[0]) if len(row) > 0 else []
        if not k_nums:
            continue
        k_val = int(k_nums[0])
        if k_val < 3 or k_val > 10:
            continue
        if k_val not in ks:
            ks.append(k_val)
        for l_val in ls:
            col_idx = header_cols[l_val]
            if col_idx >= len(row):
                continue
            cell = row[col_idx]
            lower = _parse_cell_lower_bound(cell)
            if lower is None:
                continue
            bounds[(k_val, l_val)] = lower

    if not bounds:
        raise ValueError("No bounds parsed from the table.")

    return ks, ls, bounds


def parse_table_ia(
    pdf_path: str,
) -> Tuple[List[int], List[int], Dict[Tuple[int, int], int], str]:
    # Table Ia is on page 4 (1-indexed) in the DS1 PDF.
    # Try camelot (best for lattice tables). Fall back to pdfplumber.
    try:
        import camelot  # type: ignore

        tables = camelot.read_pdf(pdf_path, pages="4", flavor="lattice")
        if tables:
            # Pick the largest table on the page.
            tables = sorted(tables, key=lambda t: t.df.size, reverse=True)
            ks, ls, bounds = _parse_table_df(tables[0].df.values.tolist())
            return ks, ls, bounds, "camelot"
    except Exception:
        pass

    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(pdf_path) as pdf:
            page = pdf.pages[3]
            table = page.extract_table(
                {
                    "vertical_strategy": "lines",
                    "horizontal_strategy": "lines",
                    "intersection_tolerance": 5,
                    "snap_tolerance": 3,
                    "join_tolerance": 3,
                    "edge_min_length": 3,
                }
            )
        if table:
            ks, ls, bounds = _parse_table_df(table)
            return ks, ls, bounds, "pdfplumber"
    except Exception:
        pass

    raise RuntimeError(
        "Failed to parse Table Ia. Install 'camelot' (recommended) or 'pdfplumber'."
    )


def build_matrix(
    ks: List[int], ls: List[int], bounds: Dict[Tuple[int, int], int]
) -> List[List[Optional[int]]]:
    matrix: List[List[Optional[int]]] = []
    for k in ks:
        row: List[Optional[int]] = []
        for l in ls:
            if k > l:
                row.append(bounds.get((l, k)))
            else:
                row.append(bounds.get((k, l)))
        matrix.append(row)
    return matrix


def write_csv(
    csv_path: str,
    ks: List[int],
    ls: List[int],
    bounds: Dict[Tuple[int, int], int],
    source: str,
) -> None:
    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["k", "l", "lower_bound", "source", "extracted_at"])
        extracted_at = datetime.utcnow().isoformat(timespec="seconds") + "Z"
        for k in ks:
            for l in ls:
                if k > l:
                    val = bounds.get((l, k))
                else:
                    val = bounds.get((k, l))
                if val is None:
                    continue
                writer.writerow([k, l, val, source, extracted_at])


def plot_heatmap(
    png_path: str, ks: List[int], ls: List[int], matrix: List[List[Optional[int]]]
) -> None:
    try:
        import numpy as np  # type: ignore
        import matplotlib.pyplot as plt  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "Plotting requires numpy and matplotlib. Install them and rerun."
        ) from exc

    data = np.array(
        [[v if v is not None else np.nan for v in row] for row in matrix], dtype=float
    )

    fig, ax = plt.subplots(figsize=(11, 6.5))
    cmap = plt.cm.viridis
    im = ax.imshow(data, aspect="auto", cmap=cmap)

    ax.set_xticks(range(len(ls)))
    ax.set_yticks(range(len(ks)))
    ax.set_xticklabels([str(l) for l in ls])
    ax.set_yticklabels([str(k) for k in ks])
    ax.set_xlabel("l")
    ax.set_ylabel("k")
    ax.set_title("Lower bounds for Ramsey numbers R(k,l) (Table Ia, DS1)")

    for i, k in enumerate(ks):
        for j, l in enumerate(ls):
            val = matrix[i][j]
            if val is None:
                continue
            ax.text(j, i, str(val), ha="center", va="center", fontsize=7, color="white")

    fig.colorbar(im, ax=ax, shrink=0.8, label="Lower bound")
    fig.tight_layout()
    fig.savefig(png_path, dpi=200)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download DS1 and visualize lower bounds for R(k,l)."
    )
    parser.add_argument("--pdf-url", default=PDF_URL)
    parser.add_argument("--pdf-path", default=DEFAULT_PDF_PATH)
    parser.add_argument("--png-path", default=DEFAULT_PNG_PATH)
    parser.add_argument("--csv-path", default=DEFAULT_CSV_PATH)
    parser.add_argument(
        "--ca-bundle",
        default=None,
        help="Path to a PEM CA bundle file to use for SSL verification.",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Disable SSL certificate verification for PDF download.",
    )
    args = parser.parse_args()

    download_pdf(
        args.pdf_url,
        args.pdf_path,
        verify_ssl=not args.insecure,
        ca_bundle=args.ca_bundle,
    )
    ks, ls, bounds, parser_used = parse_table_ia(args.pdf_path)

    matrix = build_matrix(ks, ls, bounds)
    plot_heatmap(args.png_path, ks, ls, matrix)
    write_csv(
        args.csv_path,
        ks,
        ls,
        bounds,
        source=f"DS1 Table Ia via {parser_used}",
    )

    print(f"Wrote plot to {args.png_path}")
    print(f"Wrote data to {args.csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
