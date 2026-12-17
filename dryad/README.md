# Scripts for the Dryad dataset

These scripts belong to the dataset

> Tamba, H. Data from: Grader non-determinism after the withdrawal of sampling controls: raw verdicts across Anthropic and OpenAI. Dryad. https://doi.org/10.5061/dryad.4xgxd25rn

which holds the per-call records behind arXiv:2606.26185. They rebuild every derived file of the dataset from its source records and recompute the tables of the article.

## Use

Download the dataset, and place this `code/` folder at its root, beside `data/` and `provenance/`. Then, from that root:

    python code/build_raw_verdicts.py        # data/source_records -> data/raw_verdicts, data/items
    python code/compute_entropy_index.py     # data/raw_verdicts -> data/derived/cells.csv, conditions.csv
    python code/reproduce_tables.py          # data/derived -> paper_tables, reproduction_check.csv
    python code/summarize_tokens.py          # data/raw_verdicts -> provenance/token_totals.csv
    python code/make_manifest.py             # MANIFEST.csv
    python -m unittest discover -s code/tests

Python 3.9 or later, standard library only. The tests run without the dataset.

## Files

- `code/formula.md`: the definition of the entropy index, in the words of the article.
- `code/compute_entropy_index.py`: the implementation, and the per-item and per-condition tables.
- `code/build_raw_verdicts.py`: one row per call, in one fixed set of columns, from the harness output.
- `code/reproduce_tables.py`: recomputes the article's tables and compares them with `code/expected_paper_values.json`, the values as printed. It exits with an error if a printed value is not reproduced.
- `code/grading_prompt.py`: the seven items, the prompt template and the verdict extraction, as the harness in `src/` used them.
- `code/summarize_tokens.py`, `code/make_manifest.py`: token totals and the file manifest.
- `code/tests/`: a small fixture with its expected output, and tests that check the implementation against values worked by hand.

## License

The scripts in this folder are code and are covered by the MIT License in [`LICENSE`](../LICENSE).
