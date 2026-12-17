# The entropy index

The paper (arXiv:2606.26185, section "An index that survives the withdrawal") defines the index in these words:

> For a binary grade over n runs of one item, let H be the Shannon entropy of the observed C/I distribution in bits. A binary grade carries at most one bit, so H is already on [0,1] and needs no further normalization: H=0 is a unanimous item and H=1 is an item on which the judge has retained nothing. I report the per-item H and the condition mean H-bar.

Written out, for one item under one condition:

    n   = n_C + n_I                      (runs that returned a verdict)
    p_C = n_C / n,   p_I = n_I / n
    H   = - ( p_C * log2(p_C) + p_I * log2(p_I) ),   with 0 * log2(0) = 0

    H-bar = mean of H over the items of the condition

Conventions used in this dataset, all taken from the paper:

- n counts only the runs that returned a verdict of C or I. A run that returned no verdict, a call the provider rejected, a call that failed for lack of credit and a call the model refused are kept as rows in `data/raw_verdicts/` and counted in `n_calls`, and are left out of `n_counted`.
- H is not defined when n = 0. Such a cell has an empty `entropy_index` and is left out of H-bar. The one condition where this happens is Claude Opus 4.8 at temperature=0 in June 2026, where all 70 calls were rejected.
- An item is "split" (`split_flag` = 1) when both verdicts occur at least once among the counted runs.
- `split_share` is min(n_C, n_I) / n, the share of the counted verdicts that went to the minority grade.

`compute_entropy_index.py` implements this in `entropy_index()` and `split_share()`. `tests/test_entropy_index.py` checks the implementation against values worked by hand from the formula above and against a small fixture.
