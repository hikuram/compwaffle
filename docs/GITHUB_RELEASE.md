# Publishing a GitHub source release (v0.1.4)

This repository is ready for review as **compwaffle v0.1.4**. Creating archives
or testing builds does **not** itself publish them to GitHub or PyPI.

1. Review `README.md`, `docs/EXCEL.md`, `LICENSE`, and
   `examples/data/README.md` (MIT library versus CC BY 4.0 dataset), and `src/compwaffle/CMASHER_LICENSE.txt` (bundled CMasher palette samples).
2. Run `python -m pip install -e '.[dev,excel]'`, `python -m pytest -q`,
   and `python examples/python_in_excel/build_from_csv.py`.
3. Confirm a generated sample recalculates in supported Microsoft 365 Excel.
4. Publish through the existing repository (do not recreate it):

```bash
git add .
git commit -m "Release compwaffle v0.1.4"
git tag v0.1.4
git push origin main
git push origin v0.1.4
gh release create v0.1.4 --title "compwaffle v0.1.4 — Static Palette Catalog" \
  --notes "Adds a static palette catalog to generated Excel workbooks, with six Tol variants, CMasher rainforest/neon, and configurable continuous-map sample counts. Fixes mixed-cell corner-shape averaging in both rendering engines without changing the public drawing API or Python in Excel environment ID."
```

If your release branch is not `main`, change the push command accordingly.
PyPI publication is optional and separate. Excel's Python execution is
Microsoft 365 cloud-hosted; generation and structural tests do not replace
an Excel runtime compatibility check.
