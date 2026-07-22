"""
v0.4.1 批次腳本邊界測試：
  1. 只有一筆目標資料 → bc is None，不崩潰，輸出空 CSV（只有 header）
  2. counterexamples 為空 → 只輸出 header，不寫空資料列

直接 exec run_phase3 的核心邏輯，不依賴外部 CSV。
"""
import sys, csv, tempfile, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from quote_parser import judge_pair, load_entities, load_rules
from quote_parser.schema_validator import validate_rules
from importlib.resources import files

DATA_DIR = files("quote_parser").joinpath("data")
entities_doc, by_name, _ = load_entities(DATA_DIR.joinpath("entities.yaml"))
rules = load_rules(DATA_DIR.joinpath("comparison_rules.yaml"))
validate_rules(entities_doc, rules)
sys_ov = rules['category_scoped_rules']['system_type']['entity_overrides']
entity_specific = rules.get('entity_specific', {})

# ── 共用 write_csv（與 run_phase3.py 相同邏輯）──
def write_csv(path, rows, fieldnames=None):
    if not rows and not fieldnames:
        return
    fields = fieldnames if fieldnames else list(rows[0].keys())
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        if rows:
            w.writerows(rows)

PASS = FAIL = 0

def check(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        print(f"PASS {name}")
        PASS += 1
    else:
        print(f"FAIL {name}" + (f': {detail}' if detail else ''))
        FAIL += 1

# ── Case 1: 只有一筆目標資料，bc 為 None ──
single_row = [{
    '_row_id': 0,
    '品名': 'SGP管',
    '規格': 'CNS6445 4"',
    '單位': 'M',
    '系統子類': '泡沫設備工程',
    '別稱': 'SGP管',
}]
baseline = []
from rapidfuzz import fuzz
from collections import Counter

def text(r):
    return f"{r['品名']} {r.get('別稱','').replace('、',' ')}"

for i, q in enumerate(single_row):
    best = -1; bc = None
    for j, c in enumerate(single_row):
        if i == j: continue
        s = fuzz.token_set_ratio(text(q), text(c))
        if s > best: best, bc = s, c
    if bc is None:
        continue  # 守衛生效，不崩潰
    baseline.append({'q': q['_row_id'], 'c': bc['_row_id']})

check("單筆目標資料不崩潰（bc is None 守衛）", len(baseline) == 0,
      f"baseline 應為空，實際有 {len(baseline)} 筆")

# ── Case 2: counterexamples 空集合只寫 header ──
with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
    tmppath = f.name

write_csv(tmppath, [],
          fieldnames=['query_row_id','candidate_row_id','entity_id',
                      'fuzzy_score','comparison_status','reason_codes'])
with open(tmppath, encoding='utf-8-sig') as f:
    lines = f.readlines()
os.unlink(tmppath)
check("counterexamples 空集合只寫 header（1 行）", len(lines) == 1,
      f"實際行數: {len(lines)}, 內容: {lines}")
check("counterexamples header 欄位正確",
      'query_row_id' in lines[0] and 'reason_codes' in lines[0])

# ── Case 3: baseline 有資料時正常寫出 ──
with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
    tmppath2 = f.name
dummy = [{'a': '1', 'b': '2'}, {'a': '3', 'b': '4'}]
write_csv(tmppath2, dummy)
with open(tmppath2, encoding='utf-8-sig') as f:
    lines2 = f.readlines()
os.unlink(tmppath2)
check("非空集合正常寫出（header + 2 行資料 = 3 行）", len(lines2) == 3,
      f"實際行數: {len(lines2)}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
