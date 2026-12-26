import copy

import pandas as pd
import pytest
import yaml

from src.classify import classify, load_mapping
from src.load import ROOT

PATH = ROOT / "config" / "control_mapping.yaml"
MAPPING = load_mapping(PATH)


@pytest.mark.parametrize("classification, technique, target, category, weakness", [
    ("Key Compromise", "Hot Wallet Key Compromised", "CEX", "access_key_management", "organisational"),
    ("Social Engineering", "Phishing", "Wallet", "access_key_management", "organisational"),
    ("Access Control", "Improper Access Control", "CEX", "access_key_management", "organisational"),
    ("Access Control", "Improper Access Control", "DeFi Protocol", "code_change_management", "technical"),
    ("Access Control", "Uninitialized Proxy", "Payments", "code_change_management", "technical"),
    ("Frontend & Infrastructure", "Key Leaked via Infrastructure", "CEX", "access_key_management", "organisational"),
    ("Frontend & Infrastructure", "DNS Hijack", "DeFi Protocol", "third_party_bridge", "organisational"),
    ("Frontend & Infrastructure", "Frontend Compromise", "DeFi Protocol", "code_change_management", "organisational"),
    ("Bridge & Cross-Chain", "Forged Proof", "DeFi Protocol", "third_party_bridge", "technical"),
    ("Oracle Manipulation", "Stale Oracle Price", "DeFi Protocol", "external_data", "technical"),
    ("Oracle Manipulation", "Unknown", "DeFi Protocol", "unknown", "unclear"),
    ("Protocol Logic", "Unknown", "Token", "unknown", "unclear"),
    ("Protocol Logic", "Swap Logic Flaw", "DeFi Protocol", "code_change_management", "technical"),
    ("Governance", "Malicious Proposal", "DAO", "governance", "organisational"),
    ("Rugpull", "Admin Drain", "Token", "internal_fraud", "organisational"),
    ("A label never seen", "Something", "Other", "unknown", "unclear"),
])
def test_rules(classification, technique, target, category, weakness):
    row = pd.DataFrame([{"classification": classification, "technique": technique, "target_type": target}])
    result = classify(row, MAPPING).loc[0]
    assert (result["rule_category"], result["rule_weakness"]) == (category, weakness)


def test_bridge_target_with_stolen_key_is_an_access_failure():
    row = pd.DataFrame([{"classification": "Key Compromise", "technique": "Validator Key Compromised",
                         "target_type": "DeFi Protocol", "is_bridge": True}])
    assert classify(row, MAPPING).loc[0, "rule_category"] == "access_key_management"


def test_alternative_defaults_to_the_category():
    rows = pd.DataFrame([
        {"classification": "Access Control", "technique": "Improper Access Control", "target_type": "Token"},
        {"classification": "Reentrancy", "technique": "Reentrancy", "target_type": "Token"},
    ])
    assert classify(rows, MAPPING)["rule_alternative"].tolist() == ["access_key_management", "code_change_management"]


@pytest.mark.parametrize("change", [
    lambda m: m["rules"][0].update(category="typo"),
    lambda m: m["rules"][0].update(alternative="typo"),
    lambda m: m["rules"][0].update(weakness="typo"),
    lambda m: m["rules"][0].update(id=m["rules"][1]["id"]),
    lambda m: m["rules"][0].update(when={"typo": []}),
    lambda m: m["rules"].pop(),
])
def test_broken_mapping_is_rejected(tmp_path, change):
    mapping = copy.deepcopy(MAPPING)
    change(mapping)
    path = tmp_path / "mapping.yaml"
    path.write_text(yaml.safe_dump(mapping, sort_keys=False), encoding="utf-8")
    with pytest.raises(ValueError):
        load_mapping(path)
