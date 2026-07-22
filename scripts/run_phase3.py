"""
Phase 3 批次分析：baseline vs guarded。
用法: python scripts/run_phase3.py <csv路徑>
輸出: baseline_matches.csv, guarded_matches.csv, counterexamples.csv (當前目錄)
"""
import csv, sys
from pathlib import Path
from importlib.resources import files
from rapidfuzz import fuzz
from collections import Counter

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
from quote_parser import judge_pair, load_entities, load_rules
from quote_parser.schema_validator import validate_rules, SchemaError

DATA_DIR = files("quote_parser").joinpath("data")
try:
    entities_doc, by_name, _ = load_entities(DATA_DIR.joinpath("entities.yaml"))
    rules = load_rules(DATA_DIR.joinpath("comparison_rules.yaml"))
    validate_rules(entities_doc, rules)
except SchemaError as e:
    print(f"SCHEMA ERROR: {e}", file=sys.stderr)
    sys.exit(2)
sys_ov = rules['category_scoped_rules']['system_type']['entity_overrides']
entity_specific = rules.get('entity_specific', {})

CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else None
if not CSV_PATH:
    print("用法: python scripts/run_phase3.py <csv路徑>", file=sys.stderr)
    sys.exit(2)

TARGETS = ['不銹鋼防震接頭','拉柄式底閥','空調箱','保溫管','ICV多功能平衡閥',
           '熔斷式防火閘門','SGP管','EMT管','LED崁燈','離子免再充填式接地電極']

with open(CSV_PATH, encoding='utf-8-sig') as f:
    allrows = list(csv.DictReader(f))
for i, r in enumerate(allrows):
    r['_row_id'] = i
rows = [r for r in allrows if r['品名'] in TARGETS]
print(f"目標品類資料列數: {len(rows)}")

def text(r):
    al = r['別稱'].replace('、', ' ') if r['別稱'] else ''
    return f"{r['品名']} {al}"

baseline, guarded, counterex = [], [], []
status_ct = Counter()

for i, q in enumerate(rows):
    qt = text(q); best = -1; bc = None
    for j, c in enumerate(rows):
        if i == j: continue
        s = fuzz.token_set_ratio(qt, text(c))
        if s > best: best, bc = s, c
    if bc is None:
        # 目標品類只有一筆，無法產生候選（篩選結果集合過小）
        continue
    baseline.append({'query_row_id': q['_row_id'], 'query_name': q['品名'],
                     'query_spec': q['規格'], 'candidate_row_id': bc['_row_id'],
                     'candidate_name': bc['品名'], 'candidate_spec': bc['規格'],
                     'fuzzy_score': round(best, 1)})
    st, rs, mn = judge_pair(by_name[q['品名']], q, bc, sys_ov, entity_specific)
    status_ct[st] += 1
    guarded.append({'query_row_id': q['_row_id'], 'candidate_row_id': bc['_row_id'],
                    'entity_id': by_name[q['品名']]['entity_id'], 'comparison_status': st,
                    'reason_codes': '|'.join(rs), 'requires_rule_expansion': mn})
    if best >= 90 and st in ('excluded_conflict', 'excluded_uncertain'):
        counterex.append({'query_row_id': q['_row_id'], 'candidate_row_id': bc['_row_id'],
                          'entity_id': by_name[q['品名']]['entity_id'], 'fuzzy_score': best,
                          'comparison_status': st, 'reason_codes': '|'.join(rs)})

def write_csv(path, rows, fieldnames=None):
    """rows 為空時只寫 header，不寫空資料列。"""
    if not rows and not fieldnames:
        return
    fields = fieldnames if fieldnames else list(rows[0].keys())
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        if rows:
            w.writerows(rows)

write_csv('baseline_matches.csv', baseline)
write_csv('guarded_matches.csv', guarded)
write_csv('counterexamples.csv', counterex,
         fieldnames=['query_row_id','candidate_row_id','entity_id',
                     'fuzzy_score','comparison_status','reason_codes'])

print(f"\nbaseline_matches.csv:  {len(baseline)} 筆")
print(f"guarded_matches.csv:   {len(guarded)} 筆")
print(f"counterexamples.csv:   {len(counterex)} 筆（高分但被排除）")
print("\ncomparison_status 分布:")
for k, v in status_ct.most_common():
    print(f"  {k}: {v}")
