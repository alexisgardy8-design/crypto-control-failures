# Changes to the plan after the hypotheses were written

`docs/hypotheses.md` is kept as first written. Changes are listed here and reported in the paper.

## 26 December 2026: no double annotation

Decided before any loss was computed by control category.

- **Planned**: two people annotate 150 incidents, Cohen's kappa is computed, and the final labels are used for large losses.
- **Done**: the study has one author and no second annotator. Every incident is labelled by the rules in `config/control_mapping.yaml`.
- **Consequence**: there is no measure of agreement between people, and no measured error rate for the rules. This is a main limitation.
- **What replaces it**: every main result is computed again with the alternative labels defined in the mapping file before the analysis.

## 26 December 2026: the two largest losses read again

Decided **after** the main results were known.

- **Why**: press reports suggest that the source labels hide the way in. Bybit is labelled "Signer Phishing", but the attack went through a supplier of signing software. LuBian is labelled "Weak Key Generation", which can be read as a key management failure or as a flaw in the software that made the keys.
- **Done**: the main labels are unchanged. Three robustness checks give the results with LuBian read as a code failure, Bybit read as a supplier failure, and both.
