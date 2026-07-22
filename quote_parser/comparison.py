"""可比較性判定核心。四級 status:
  direct_price_reference  規格完全相同，可直接比單價
  series_reference_only   同系列不同尺寸，只看價格級距
  excluded_uncertain      系統無法確認，不納入參考
  excluded_conflict       硬衝突確認不可比，不納入參考

entity_specific 判定規則由 comparison_rules.yaml 驅動，不在此寫 if eid == ...。
新增品類的特殊規則只需修改 YAML；僅新增判定 primitive 時才需擴充本模組。
"""
from __future__ import annotations
import re
from quote_parser.attributes import extract_attrs, normalize_unit_dimension


# ── 判定 primitive 實作 ──────────────────────────────────────────

def _extract_perf(spec: str) -> dict:
    """抽取 AHU 類型的核心性能數值。只記數字+單位，不做換算。"""
    p: dict = {}
    m = re.search(r'(\d+(?:[,，]\d+)?)\s*CMH', spec, re.I)
    if m:
        p['airflow_cmh'] = float(m.group(1).replace(',','').replace('，',''))
    m = re.search(r'(\d+(?:\.\d+)?)\s*L/s', spec, re.I)
    if m:
        p['airflow_ls'] = float(m.group(1))
    m = re.search(r'(\d+)\s*Pa', spec)
    if m:
        p['static_pa'] = int(m.group(1))
    m = re.search(r'能量\s*[:：]?\s*(\d+(?:\.\d+)?)\s*KW', spec, re.I)
    if m:
        p['capacity_kw'] = float(m.group(1))
    return p


def _series_axis_vals(spec: str) -> list:
    """抽取規格字串中的尺寸/系列軸數值。"""
    vals = []
    for pat in [
        r'(\d+(?:[-/]\d+)*(?:\s*/\s*\d+)?)\s*"',   # 1/2" 1-1/4" 3/4"
        r'(\d+)\s*A\b',                               # 20A 65A
        r'DN\s*(\d+)(?!\d)(?![A-Za-z])',             # DN50（不匹配 DN151B）
        r'Ø\s*(\d+)',                                 # Ø50
        r'(\d+)\s*φ',                                 # 50φ
        r'(?<![A-Za-z])E-?(\d+)\b',                  # E19 E-19（不匹配 LED15）
        r'(\d+(?:\.\d+)?)\s*mm\s*t',                 # 50mm t
        r'(\d+(?:[×xX\*]\d+)+)\s*(?:CM|cm|MM|mm)',  # 100×50CM
        r'(\d+(?:\.\d+)?)\s*〞',                     # 6〞
        r'(\d+(?:\.\d+)?)\s*inch',                   # 2 inch
    ]:
        vals += re.findall(pat, spec)
    return vals


# ── primitive dispatcher ──────────────────────────────────────────

def _dispatch_entity_specific(
    spec_cfg: dict, q_row: dict, c_row: dict,
    q_attrs: dict, c_attrs: dict
) -> list[str]:
    """
    根據 comparison_rules.yaml entity_specific 的設定，通用地執行判定 primitive。
    只操作 spec_cfg 裡宣告的 primitive；不寫 if entity_id == ...。
    回傳 reason codes。
    """
    reasons: list[str] = []

    # primitive: extract_attr — 抽取單一屬性比對
    if 'extract_attr' in spec_cfg:
        key = spec_cfg['extract_attr']
        qv, cv = q_attrs.get(key), c_attrs.get(key)
        if qv and cv and qv != cv:
            reasons.append(spec_cfg['on_conflict'])
        elif (qv is None) != (cv is None):
            reasons.append(spec_cfg.get('on_missing', 'MISSING_CRITICAL_ATTRIBUTE'))

    # primitive: perf_extractor — 數值性能比對（如 AHU 風量/靜壓）
    if spec_cfg.get('perf_extractor') == 'numeric_perf':
        perf_keys = spec_cfg.get('perf_keys', [])
        qp = _extract_perf(q_row['規格'])
        cp = _extract_perf(c_row['規格'])
        numeric_conflict = any(
            k in qp and k in cp and qp[k] != cp[k]
            for k in perf_keys
        )
        if numeric_conflict:
            reasons.append(spec_cfg['on_numeric_conflict'])
        elif q_row['規格'].strip() != c_row['規格'].strip():
            # 抽不到明確數值差異，但規格確實不同 → 不確定排除
            reasons.append(spec_cfg['on_spec_textual_diff'])

    return reasons


# ── 主判定函式 ────────────────────────────────────────────────────

def judge_pair(
    entity: dict,
    q_row: dict,
    c_row: dict,
    system_overrides: dict,
    entity_specific: dict | None = None,
) -> tuple[str, list[str], bool]:
    """
    entity: entities.yaml 的單一 entity dict
    q_row/c_row: dict，需含 品名/規格/單位/系統子類
    system_overrides: comparison_rules.yaml system_type.entity_overrides
    entity_specific: comparison_rules.yaml entity_specific（可選，None 時不套用）
    """
    q = extract_attrs(q_row['品名'], q_row['規格'])
    c = extract_attrs(c_row['品名'], c_row['規格'])
    reasons: list[str] = []
    eid = entity['entity_id']
    must = entity.get('must_match', [])

    # ── 單位維度衝突：主要依據是「單位」欄位 ──
    if q_row.get('單位') != c_row.get('單位'):
        q_dim = normalize_unit_dimension(q_row.get('單位', ''))
        c_dim = normalize_unit_dimension(c_row.get('單位', ''))
        if q_dim and c_dim and q_dim != c_dim:
            reasons.append('UNIT_DIMENSION_CONFLICT')
        elif q_dim is None or c_dim is None:
            reasons.append('MISSING_CRITICAL_ATTRIBUTE')

    # ── must_match 屬性比對 ──
    if 'material' in must:
        qm, cm = q.get('material'), c.get('material')
        if qm and cm and qm != cm:
            reasons.append('MATERIAL_CONFLICT')
        elif (qm is None) != (cm is None):
            reasons.append('MISSING_CRITICAL_ATTRIBUTE')

    if 'connection_type' in must:
        qc, cc = q.get('connection_type'), c.get('connection_type')
        if qc and cc and qc != cc:
            reasons.append('CONNECTION_TYPE_CONFLICT')
        elif (qc is None) != (cc is None):
            reasons.append('MISSING_CRITICAL_ATTRIBUTE')

    if 'pressure_rating' in must:
        qp, cp = q.get('pressure_rating'), c.get('pressure_rating')
        if qp and cp and qp != cp:
            reasons.append('PRESSURE_RATING_CONFLICT')
        elif (qp is None) != (cp is None):
            reasons.append('MISSING_CRITICAL_ATTRIBUTE')

    # ── system_type policy（從 overrides 讀，不寫 if eid == ...）──
    st_policy = system_overrides.get(eid, 'exclude_uncertain')
    if st_policy == 'must_match':
        if q_row.get('系統子類') != c_row.get('系統子類'):
            reasons.append('SYSTEM_TYPE_CONFLICT')

    # ── entity_specific primitive dispatcher（無 if eid == ...）──
    if entity_specific and eid in entity_specific:
        spec_reasons = _dispatch_entity_specific(
            entity_specific[eid], q_row, c_row, q, c
        )
        reasons.extend(spec_reasons)

    policy = entity.get('comparison_policy', '')

    if reasons:
        hard = any(r not in ('MISSING_CRITICAL_ATTRIBUTE', 'UNMODELED_SPEC_DIFFERENCE')
                   for r in reasons)
        status = 'excluded_conflict' if hard else 'excluded_uncertain'
        manual = ('MISSING_CRITICAL_ATTRIBUTE' in reasons or
                  'UNMODELED_SPEC_DIFFERENCE' in reasons or
                  status == 'excluded_uncertain')
        return status, reasons, manual

    if policy == 'manual_review_by_default':
        return 'excluded_uncertain', ['POLICY_MANUAL_REVIEW_BY_DEFAULT'], True

    if q_row['規格'].strip() == c_row['規格'].strip():
        return 'direct_price_reference', [], False

    q_axis = _series_axis_vals(q_row['規格'])
    c_axis = _series_axis_vals(c_row['規格'])
    if (q_axis or c_axis) and q_axis != c_axis:
        return 'series_reference_only', ['SERIES_SIZE_DIFFERENCE'], False

    return 'excluded_uncertain', ['UNMODELED_SPEC_DIFFERENCE'], True
