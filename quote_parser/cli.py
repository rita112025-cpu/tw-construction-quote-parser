"""Console entry points。規則檔透過 importlib.resources 定位，安裝後可用。"""
import sys
from importlib.resources import files
import yaml
from quote_parser import judge_pair, load_entities, load_rules
from quote_parser.schema_validator import validate_rules, SchemaError

def _data(name):
    return files("quote_parser").joinpath("data", name)

def main_regression() -> int:
    try:
        entities_doc, _, eid_to_entity = load_entities(_data("entities.yaml"))
        rules = load_rules(_data("comparison_rules.yaml"))
        validate_rules(entities_doc, rules)
    except SchemaError as e:
        print(f"SCHEMA ERROR: {e}", file=sys.stderr)
        return 2
    sys_ov = rules['category_scoped_rules']['system_type']['entity_overrides']
    entity_specific = rules.get('entity_specific', {})
    tests = yaml.safe_load(_data("regression_tests.yaml").read_text(encoding="utf-8"))['tests']

    passed = failed = 0
    for t in tests:
        e = eid_to_entity[t['entity_id']]
        # 全部資料從 YAML 讀，不再有任何 if test_id == "..." 硬編碼
        q = {'品名': e['canonical_name'], '規格': t['q_spec'],
             '單位': t.get('q_unit', ''), '系統子類': t.get('q_system', '')}
        c = {'品名': e['canonical_name'], '規格': t['c_spec'],
             '單位': t.get('c_unit', ''), '系統子類': t.get('c_system', '')}
        status, reasons, _ = judge_pair(e, q, c, sys_ov, entity_specific)
        ok_s = status == t['expected_status']
        exp_codes = t.get('expected_reason_codes', [])
        ok_c = all(code in reasons for code in exp_codes)
        if ok_s and ok_c:
            passed += 1
            print(f"PASS {t['id']}: status={status} reasons={reasons}")
        else:
            failed += 1
            print(f"FAIL {t['id']}: got {status}/{reasons} | expected {t['expected_status']}/{exp_codes}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0

def regression_entrypoint() -> None:
    raise SystemExit(main_regression())
