# CEMS Fire Notebooks

## Build the book

Install Jupyter Book 2 in your Python environment:

```bash
python -m pip install -r requirements-book.txt
```

Build the static site without executing the notebooks:

```bash
jupyter-book build --html
```

Serve the result locally:

```bash
python -m http.server --directory _build/html 8000
```

Then open `http://localhost:8000`. Alternatively, use `jupyter-book start` for
a local preview.

The book uses saved notebook outputs. Review those outputs before publishing:
they may be stale or contain information you do not want to share. Notebook
execution is deliberately not enabled during the build; the examples may
require CDS credentials, network access, and substantial downloads.

## Browser-only bar map

The book includes an interactive European bar map for 1–7 July 2024. Its data
are included in `book_europe_bars.ipynb` and become public when the book is
published. The date slider, mouse controls and hover work without a kernel. The original
bar-map notebook remains available for running with a kernel.

To prepare a different date range, use the bar-map notebook's Python
environment and CDS credentials:

```bash
python prepare_book_bars.py --start 2024-07-01 --end 2024-07-07
```

The script uses the other settings in `fwi_europe_bars.ipynb`, downloads the
requested data and replaces `book_europe_bars.ipynb`. Longer date ranges make
the book significantly larger. Review the generated data before publishing.
Rebuild the book after regenerating the map.

## GitHub Pages

The included workflow builds the book and deploys it to GitHub Pages when
changes are pushed to `develop`. In the repository's **Settings → Pages**, set
the source to **GitHub Actions**. The workflow can also be started manually.
Publishing exposes the book's contents and saved outputs publicly; review them
before pushing. No CDS credentials are needed by the workflow.
