"""載入規則檔。接受 Path 或 importlib.resources Traversable。"""
import yaml

def _read(p):
    # Traversable 有 read_text；Path 也有
    return p.read_text(encoding='utf-8') if hasattr(p, 'read_text') else open(p, encoding='utf-8').read()

def load_entities(path):
    doc = yaml.safe_load(_read(path))
    return doc, {e['canonical_name']: e for e in doc['entities']}, \
           {e['entity_id']: e for e in doc['entities']}

def load_rules(path):
    return yaml.safe_load(_read(path))
