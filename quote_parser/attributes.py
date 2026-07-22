"""從規格字串抽取工程屬性。抽不到即 None，交由 judge 判定 excluded_uncertain。"""
import re

# 單位欄位 → 維度 (主要來源)
_UNIT_DIM_MAP = {
    # length
    'M': 'length', '公尺': 'length', 'm': 'length',
    # area
    '㎡': 'area', '平方公尺': 'area', 'm2': 'area', 'M2': 'area',
    # piece
    '只': 'piece', '個': 'piece', '支': 'piece', '台': 'piece',
    '具': 'piece', '組': 'piece', '套': 'piece', '根': 'piece',
    '條': 'piece', '桶': 'piece', '罐': 'piece',
    # composite
    '式': 'composite', '一式': 'composite', '批': 'composite',
}

def normalize_unit_dimension(unit_str: str) -> str | None:
    """
    把「單位」欄位正規化成維度字串。
    主要依據是正式單位欄位，不混入規格文字推斷。
    回傳: 'length' | 'area' | 'piece' | 'composite' | None (未知)
    """
    if not unit_str:
        return None
    return _UNIT_DIM_MAP.get(unit_str.strip())


def extract_attrs(name, spec):
    a = {}
    if re.search(r'SUS\s*304|不[鏽銹]鋼\s*304', spec):
        a['material'] = 'SUS304'
    elif re.search(r'SUS\s*316|不[鏽銹]鋼\s*316', spec):
        a['material'] = 'SUS316'
    elif re.search(r'FCD\s*-?\s*40', spec):
        a['material'] = 'FCD40'
    elif re.search(r'SUS\b', spec):
        a['material'] = 'SUS'
    elif re.search(r'青銅', spec):
        a['material'] = 'bronze'
    elif re.search(r'球狀石墨鑄鐵', spec):
        a['material'] = 'ductile_iron'

    if re.search(r'法蘭|Flange', spec, re.I):
        a['connection_type'] = 'flanged'
    elif re.search(r'牙口|內牙|管牙|螺牙|螺紋|threaded', spec, re.I):
        a['connection_type'] = 'threaded'

    m = re.search(r'JIS\s*-?\s*(\d+)K', spec)
    if m:
        a['pressure_rating'] = f'JIS{m.group(1)}K'
    else:
        m2 = re.search(r'(\d+)K\b', spec)
        if m2:
            a['pressure_rating'] = f'{m2.group(1)}K'
        else:
            m3 = re.search(r'(\d+)\s*Kg/cm', spec)
            a['pressure_rating'] = f'{m3.group(1)}Kg/cm2' if m3 else None

    # unit_dim 不在此抽取：由 normalize_unit_dimension(單位欄位) 在 judge_pair 裡判定

    m4 = re.search(r'防火\s*(\d+)\s*小時', spec)
    if m4:
        a['fire_rating'] = f'{m4.group(1)}h'

    for kw in ['電力接地系統', '製程設備接地系統', 'ESD靜電放電接地系統',
               '電信MIS設備系統接地', '電信MIS用', '避雷接地系統']:
        if kw in spec:
            a['usage_system'] = kw
            break
    return a
