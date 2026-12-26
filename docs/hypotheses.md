# Hypotheses

Written on 26 December 2026, before any loss was computed by control category.
If the data contradict a hypothesis, the paper says so.

## What was already known when this was written

This is not a blind pre-registration. While checking whether the file was usable, the following had been seen:

- the distribution of all amounts, and the share of the largest and of the five largest losses;
- the names, dates, amounts and target types of the 30 largest losses;
- the number of incidents per original classification, technique, target type and year;
- public press coverage of some large cases, including Bybit (2025) and Binance (October 2026).

No total, median or ranking of losses by classification, technique or control category had been computed.
H1 and H3 may still be influenced by public knowledge of famous cases. The paper must state this.

## Research questions

1. Which control failures lie behind the largest thefts, and do they differ from those behind ordinary incidents?
2. Does the profile differ between centralised platforms and DeFi?
3. Do the requirements of DORA and MiCA address the controls that failed in the largest losses?

## Definitions fixed in advance

- **Loss**: gross amount in US dollars at the time of the incident, as reported by the source.
- **Missing loss**: an amount of 0 is treated as missing, never as a loss of zero.
- **Large loss**: more than USD 50 million. Sensitivity: USD 20 million and USD 100 million.
- **Technical weakness**: the attacker used a flaw in code, protocol design, a price feed or bridge verification.
- **Organisational weakness**: the attacker used people, credentials, keys, decision rights or a service provider.

The two groups are not perfectly separate. A code flaw that reaches production is also a failure of review and testing, which is a classic control. The paper therefore reports two readings:

- *narrow*: technical against organisational weakness, as defined above;
- *broad*: every category read as a failed control, with code validation counted as a classic control.

## Hypotheses

| | Hypothesis | Test | Supported if |
|---|---|---|---|
| H1 | Organisational weaknesses are more frequent among large losses than among other losses. | Difference in shares and odds ratio with 95% intervals, Fisher exact test | The interval of the odds ratio is above 1 at USD 50 million, with the same direction at USD 20 and 100 million |
| H2 | The median loss differs between control categories, and is highest for access and key management. | Kruskal-Wallis, pairwise tests with Holm correction, Cliff's delta, bootstrap medians | The global test rejects at 5% and access and key management has the highest median |
| H3 | Access and key management accounts for a larger share of incidents on centralised platforms than in DeFi. | Difference in shares with 95% interval, Fisher exact test | The interval excludes 0 |
| H4 | Losses are highly concentrated: the top 5% of incidents make up more than half of the total. | Shares of the top 1%, 5% and 10%, Lorenz curve | The share of the top 5% is above 50%, with and without LuBian |
| H5 | The upper tail is heavy, with a GPD shape parameter above 0. | Peaks over threshold at several thresholds, bootstrap intervals | The interval excludes 0 at most thresholds |

Total loss by category is reported but no hypothesis rests on it, because a few incidents can change the ranking.

Research question 3 is a reading of legal texts. It is not a statistical test and cannot show that regulation reduces losses.

## Which labels are used

- For large losses, every incident is annotated by two people, so results do not depend on the automatic rules.
- For other losses, the main estimate uses the annotated random sample with sampling weights. The rule-based labels for all incidents are a second estimate.
- If the two estimates disagree, the paper reports both and draws no firm conclusion.

## Checks decided in advance

- without LuBian, and without the five largest losses;
- incidents of type "Improper Access Control" assigned the other way;
- incidents of unknown technique assigned to code validation;
- Binance (29 October 2026) added, although it falls after the end of the source file;
- annotated cases only;
- losses net of returned funds, as a secondary check only, because returns are recorded for few incidents.

## What this study does not estimate

It does not estimate a probability of being hacked. The number of exposed platforms is unknown.
It observes controls that failed, not controls that worked, so it cannot rank controls by effectiveness.
