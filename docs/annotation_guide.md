# Annotation guide

## Goal

For each incident, name the control whose failure let the attacker take the funds.
Two people annotate the same 150 incidents separately. Their agreement is then measured.

## Rules of the exercise

1. Work alone. Do not discuss cases or look at the other file until both are finished.
2. The labels must be your own judgement, not the output of an AI tool.
3. Do not open `config/control_mapping.yaml`, `data/raw/` or `data/processed/`. They show what the automatic rules or the source propose.
4. Do not look up the incident on DefiLlama: its label is what the rules are built on.
5. Read at least one independent source, for example the report of the victim, a security firm, [SlowMist Hacked](https://hacked.slowmist.io) or [Rekt News](https://rekt.news). Copy its link in `evidence_url`.
6. If the sources do not explain the cause, choose `unknown`. Do not guess.

## Files

| Annotator | File |
|---|---|
| First | `data/annotations/annotator_1.csv` |
| Second | `data/annotations/annotator_2.csv` |

The rows are in a different random order in each file. Do not change the first six columns.

| Column to fill | Required | Values |
|---|---|---|
| `control_category` | yes | one of the seven codes below |
| `weakness` | yes | `technical`, `organisational` or `unclear` |
| `confidence` | no | `1` (low), `2` (medium), `3` (high) |
| `second_category` | no | another code, if a second control also failed |
| `evidence_url` | recommended | link to the source used |
| `comment` | no | free text |

## The main question

> Which control, if it had worked, would most directly have stopped the theft?

Classify the **cause**, not the target. A bridge robbed with stolen keys is `access_key_management`, not `third_party_bridge`.
Classify how the attacker **got in**, not how the funds were moved afterwards.

## Categories

| Code | Choose it when | Do not choose it when |
|---|---|---|
| `access_key_management` | A key, password or session was stolen, leaked, guessed or badly generated. A person was tricked into giving access or signing. | The contract simply had no permission check: `code_change_management` |
| `code_change_management` | The code or its settings were wrong: logic, arithmetic, reentrancy, missing check, faulty update or deployment. | The code worked as intended but used a false price: `external_data` |
| `external_data` | The protocol relied on a price or other outside data that was manipulated, late or wrong. | A large loan was used to win a vote: `governance` |
| `third_party_bridge` | A supplier was the way in (software, hosting, domain name, custody). Or the check of messages between chains failed. | The victim's own staff or keys were compromised: `access_key_management` |
| `governance` | Voting or proposal rights were used to take the funds, or decision rights were too concentrated or unchecked. | An administrator's key was stolen: `access_key_management` |
| `internal_fraud` | The team, an employee or the founder took the funds, according to a credible source. | An insider is only suspected: choose the control that failed, and note the suspicion |
| `unknown` | The cause is not public, or sources contradict each other. | You hesitate between two causes: choose the more direct one and fill `second_category` |

## Order of questions

Stop at the first "yes".

1. Is the cause undocumented? `unknown`
2. Did an insider take the funds, according to a credible source? `internal_fraud`
3. Did the attacker use voting or proposal rights? `governance`
4. Did the attacker come through a supplier, or through the check of messages between chains? `third_party_bridge`
5. Did the attacker use a key, an account or a person's approval? `access_key_management`
6. Did the attacker use a false, late or manipulated price or data feed? `external_data`
7. Was the code or its configuration wrong? `code_change_management`

## Weakness

- `technical`: the flaw was in code, protocol design, a price feed or bridge verification.
- `organisational`: the flaw was in people, credentials, keys, decision rights or a supplier's service.
- `unclear`: the sources do not allow a choice.

This column is separate from the category. A bridge message flaw is `technical`; a hijacked domain name is `organisational`. Both are `third_party_bridge`.

## Practice cases

These cases are invented for training. They are not real incidents and are not in the sample.

| Case | Category | Weakness |
|---|---|---|
| An engineer opens an infected file. The attacker uses the engineer's access to order withdrawals. | `access_key_management` | `organisational` |
| Anyone could call the function that sets the owner of a contract. | `code_change_management` | `technical` |
| The attacker pushes up the price of a small token, then borrows against it. | `external_data` | `technical` |
| Three of five bridge validator keys are stolen. | `access_key_management` | `organisational` |
| A bridge accepts a forged proof of deposit. | `third_party_bridge` | `technical` |
| The provider of a signing interface is hacked, and the victim signs a false transaction. | `third_party_bridge`, second `access_key_management` | `organisational` |
| Borrowed tokens are used to pass a vote that empties the treasury. | `governance` | `organisational` |
| The company says "we were hacked" and gives no detail. | `unknown` | `unclear` |

## After the annotation

1. Cohen's kappa is computed for both columns, before any discussion.
2. The two annotators discuss their disagreements and agree on a final label.
3. The automatic rules are compared with the final labels (precision and recall).
4. If agreement is weak, the definitions are revised and this is reported in the paper.
