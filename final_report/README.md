# Final report

This folder holds the CS 329Z final report, "Verifying Tool Outcomes in Agent Harnesses: When Should the Harness Check the State?", written in the ICLR 2027 template. `main.tex` is the main document, and it includes `appendix.tex` and cites `references.bib`. `main.pdf` is the compiled version.

## Compile on Overleaf

Zip this folder and upload it to Overleaf (New Project → Upload Project). Set the compiler to pdfLaTeX and the main document to `main.tex`. The folder contains everything the build needs:

- `iclr2027_conference.sty`, `.bst`, `fancyhdr.sty`, `natbib.sty` and `math_commands.tex` are the official template files. I changed the header line in the `.sty` to "CS 329Z Final Project, Stanford University".
- `figures/*.pdf` are the vector figures. The architecture diagram (Figure 1) is drawn in TikZ inside `main.tex`.
- `data/` holds the CSVs behind every retail number.

## Regenerate the numbers and figures

Run these commands from the repository root:

```sh
../tau2-bench/.venv/bin/python -m scripts.report_numbers --out final_report/data   # retail numbers with intervals
python3 final_report/scripts/make_figures.py                                       # figures/*.pdf
```

`scripts.report_numbers` reads the raw retail runs under `outputs/`, which come from the [Hugging Face dataset](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs); the [main README](../README.md#download-the-saved-runs) shows how to download it. The figure script needs matplotlib. The coding figure reads `outputs/coding_analysis/main/arms.csv`, which is committed.
