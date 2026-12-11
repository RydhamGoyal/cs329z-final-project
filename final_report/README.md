# Final report

This folder holds the CS 329Z final report, "Verifying Tool Outcomes in Agent Harnesses: When Should the Harness Check the State?", in the ICLR 2027 template. [`main.pdf`](main.pdf) is the compiled paper.

## Layout

| Path | Contents |
|---|---|
| `main.tex` | The paper. It includes `appendix.tex`, cites `references.bib`, and draws the architecture diagram (Figure 1) in TikZ. |
| `appendix.tex`, `references.bib` | The appendix and the bibliography. |
| `figures/` | The vector figures `retail_faults.pdf`, `coding_pass.pdf` and `timing.pdf`. |
| `data/` | The CSVs behind every retail number: `main_arms.csv`, `main_contrasts.csv`, `replication_arms.csv` and `replication_contrasts.csv`. |
| `scripts/make_figures.py` | Draws the three figures. |
| `iclr2027_conference.sty`, `.bst`, `fancyhdr.sty`, `natbib.sty`, `math_commands.tex` | The official template files. I changed the header line in the `.sty` to "CS 329Z Final Project, Stanford University". |

## Compile

Zip this folder and upload it to Overleaf (New Project → Upload Project), then set the compiler to pdfLaTeX and the main document to `main.tex`. The folder contains everything the build needs.

## Rebuild the numbers and figures

Run these commands from the repository root:

```sh
../tau2-bench/.venv/bin/python -m scripts.report_numbers --out final_report/data   # retail numbers with intervals
python3 final_report/scripts/make_figures.py                                       # figures/*.pdf
```

[`scripts/report_numbers.py`](../scripts/report_numbers.py) applies the corrected scorer to the raw retail runs under `outputs/`. Those runs come from the [Hugging Face dataset](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs), and the [main README](../README.md#download-the-saved-runs) shows how to download them. The figure script needs matplotlib. It reads `data/main_arms.csv` for the retail figure and the committed `outputs/coding_analysis/main/arms.csv` for the coding panels. The ToolSandbox counts in Figure 3a are written into the script; they come from `docs/results/tables/retail_main_presentation_evidence.json` and [`docs/results/toolsandbox_direct_api.md`](../docs/results/toolsandbox_direct_api.md). The "Reproduce the paper" section of the [main README](../README.md) maps every other table and figure to its commands, including the environment setup that `scripts.report_numbers` needs.
