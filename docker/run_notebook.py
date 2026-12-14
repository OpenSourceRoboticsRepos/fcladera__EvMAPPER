#!/usr/bin/env python3
"""Execute one of the repository notebooks headlessly on a given bag.

Usage: run_notebook.py <notebook.ipynb> <VARIABLE> <bag path> <executed_out.ipynb>

The notebooks hard-code the authors' bag paths (lines `BAG = Path(...)` or
`SYNCED_BAG = Path(...)`). This script replaces every top-level assignment
of <VARIABLE> by one pointing to <bag path> (or appends it when all of
them are commented out), runs all cells with nbclient
(stopping at the first failing assert) and saves the executed notebook.
"""
import re
import sys

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError


def main():
    nb_path, var, bag, out_path = sys.argv[1:5]
    nb = nbformat.read(nb_path, as_version=4)
    pattern = re.compile(rf"^{var}\s*=\s*Path\(.*\)\s*$", re.MULTILINE)
    replaced = 0
    for cell in nb.cells:
        if cell.cell_type == "code" and pattern.search(cell.source):
            cell.source = pattern.sub(f"{var} = Path({bag!r})", cell.source)
            replaced += 1
    if not replaced:
        # offset_computation.ipynb is committed with every `BAG = ...` line
        # commented out: append the assignment to the cell that lists them.
        commented = re.compile(rf"^#\s*{var}\s*=\s*Path\(", re.MULTILINE)
        for cell in nb.cells:
            if cell.cell_type == "code" and commented.search(cell.source):
                cell.source += f"\n{var} = Path({bag!r})\n"
                replaced += 1
                break
    if not replaced:
        sys.exit(f"[run_notebook] no `{var} = Path(...)` line found in {nb_path}")
    client = NotebookClient(nb, timeout=3600, kernel_name="python3",
                            resources={"metadata": {"path": "/opt/EvMAPPER/Notebooks"}})
    status = 0
    try:
        client.execute()
    except CellExecutionError as err:
        print(f"[run_notebook] cell failed:\n{err}")
        status = 1
    nbformat.write(nb, out_path)
    for cell in nb.cells:
        for output in cell.get("outputs", []):
            text = output.get("text")
            if text:
                sys.stdout.write(text)
    print(f"[run_notebook] {nb_path}: {'OK' if status == 0 else 'FAILED'} -> {out_path}")
    sys.exit(status)


if __name__ == "__main__":
    main()
