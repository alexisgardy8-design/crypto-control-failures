# Changes to the plan after the hypotheses were written

`docs/hypotheses.md` is kept as first written. Changes are listed here and reported in the paper.

## 26 December 2026: no double annotation

Decided before any loss was computed by control category.

- **Planned**: two people annotate 150 incidents, Cohen's kappa is computed, and the final labels are used for large losses.
- **Done**: the study has one author and no second annotator. Every incident is labelled by the rules in `config/control_mapping.yaml`.
- **Consequence**: there is no measure of agreement between people, and no measured error rate for the rules. This is a main limitation.
- **What replaces it**: every main result is computed again with the alternative labels defined in the mapping file before the analysis.
