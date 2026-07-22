"""
Schema validation for entities.yaml + comparison_rules.yaml。
任何載入規則的入口都必須呼叫 validate_rules()。
失敗時 raise SchemaError（不 sys.exit，讓呼叫端決定）。
"""
from __future__ import annotations

_VALID_SYSTEM_TYPE_POLICIES = frozenset({'ignore', 'must_match'})


class SchemaError(Exception):
    """規則 schema 驗證失敗。"""


def validate_rules(entities_doc: dict, rules_doc: dict) -> None:
    """
    驗證：
    1. 每個 entity 都在 system_type.entity_overrides 中明確宣告 policy。
    2. policy 值只允許 'ignore' 或 'must_match'。
    3. entity_overrides 不包含 entities_doc 中不存在的 entity_id。

    失敗時 raise SchemaError，呼叫端應 exit 2。
    """
    entities = entities_doc.get('entities', [])
    known_ids = {e['entity_id'] for e in entities}
    overrides: dict = (
        rules_doc
        .get('category_scoped_rules', {})
        .get('system_type', {})
        .get('entity_overrides', {})
    )

    errors: list[str] = []

    # 每個 entity 必須有明確 policy
    for eid in sorted(known_ids):
        if eid not in overrides:
            errors.append(
                f"entity '{eid}' 未在 comparison_rules.yaml "
                f"category_scoped_rules.system_type.entity_overrides 中宣告 policy"
            )

    # 只允許合法 policy 值
    for eid, policy in overrides.items():
        if policy not in _VALID_SYSTEM_TYPE_POLICIES:
            errors.append(
                f"entity '{eid}' 的 system_type policy '{policy}' 不合法；"
                f"允許值：{sorted(_VALID_SYSTEM_TYPE_POLICIES)}"
            )

    # override 中不能有不存在的 entity
    for eid in overrides:
        if eid not in known_ids:
            errors.append(
                f"entity_overrides 中的 '{eid}' 不存在於 entities.yaml"
            )

    if errors:
        msg = "Schema validation 失敗：\n" + "\n".join(f"  - {e}" for e in errors)
        raise SchemaError(msg)
