# Data sources

## Main source: hacks file

| | |
|---|---|
| Local file | `data/raw/hacks.csv` (never published, listed in `.gitignore`) |
| Obtained from | Kaggle, [luthfimuthathohirin/crypto-smart-contract-hacks](https://www.kaggle.com/datasets/luthfimuthathohirin/crypto-smart-contract-hacks), file `crypto_smart_contract_hacks.csv` |
| Original source | DefiLlama Hacks, according to the Kaggle page |
| Dataset version | Version 2, last updated on 13 October 2026 according to Kaggle |
| Download date | 26 December 2026 (from the file date on disk) |
| SHA-256 | `86dff988e9f51395a76d474a24e803aafbd7b2d149af499a0fef15d82e2e0014` |

Counts, period and totals are in `paper/generated/data_quality.csv` and `paper/generated/exclusions.csv`.

### Licence

- Kaggle labels the dataset "CC0: Public Domain".
- The data come from DefiLlama. Its [terms](https://defillama.com/terms), effective 24 June 2025 and read on 26 December 2026, limit use to personal, non-commercial purposes and do not allow the data to be republished without permission.
- A third party may not be able to place DefiLlama's data in the public domain. The CC0 label is therefore not relied on.
- Its [press page](https://defillama.com/press), found through a search engine on 26 December 2026, says: "DefiLlama Data is free to use by anyone for press usage. Attribution is always appreciated." It does not mention research papers.
- The author relies on this statement to publish aggregate results, with DefiLlama credited as the source. The source file and the row-level files written to `docs/` are not published.

### How to obtain the file

1. Download the dataset from the Kaggle page above (a free account is needed).
2. Rename `crypto_smart_contract_hacks.csv` to `hacks.csv` and place it in `data/raw/`.
3. Run `python main.py`. It stops if the fingerprint is different.

### Columns used

`date`, `name`, `classification`, `technique`, `amount`, `chain`, `bridgeHack`, `targetType`, `returnedFunds`.

### Columns never read

`root_cause_category`, `cot_rationale`, `evidence_span`, `attack_surface`, `loss_severity_tier`, `recovery_status` and `confidence_score` were added by the Kaggle author. The Kaggle page describes them as the output of language models. They are not human annotations, so they are not loaded.
The `source` column is empty in every row, and there is no description of the incidents.

### Known weaknesses

- **Amounts**: gross losses in US dollars, as reported. No amount is empty, but some are 0. A theft of exactly 0 is not plausible as a loss, so 0 is treated as missing.
- **Returned funds**: 0 may mean "nothing returned" or "not recorded". One recorded return is larger than the loss; the net loss is then set to 0. The field may also mix funds recovered from the attacker with losses refunded by the platform or its owners. This has to be checked by hand for the largest cases.
- **Several chains**: each incident is one row with a list of chains, so its amount is counted once.
- **Duplicates**: no two rows are identical. Pairs of incidents close in time with a similar name or the same amount are listed in `docs/duplicate_candidates.csv`. A row is removed only after a person writes `drop_first` or `drop_second` there.
- **Coverage**: the file ends on 10 October 2026, before the Binance theft of 29 October 2026. Recent years are probably recorded more completely than early years.

## Supplementary incident

The Binance theft of 29 October 2026 is not in the source file. It is added only in a robustness check, with the amount reported by Binance and quoted by [Al Jazeera](https://www.aljazeera.com/economy/2026/10/30/binance-says-2-54bn-in-crypto-funds-frozen-amid-potential-security-issue).

## Reference texts

- Loss event types: Basel Committee on Banking Supervision, *International Convergence of Capital Measurement and Capital Standards: A Revised Framework, Comprehensive Version*, June 2006, [Annex 9](https://www.bis.org/publ/bcbs128.htm).
