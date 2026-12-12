import ast
import json
import os
import re
import threading

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
DB_FILE = os.getenv('DB_FILE', os.path.join(DATA_DIR, 'db.json'))
DUMP_PATH = os.path.join(BASE_DIR, 'database', 'nova_full.sql')

lock = threading.RLock()

INSERT_RE = re.compile(r"INSERT INTO `(\w+)`\s*\(([^)]*)\)\s*VALUES\s*(.+);\s*$")


def _empty():
    """ساختار داده‌های فروشگاه: کاربران، محصولات، سفارش‌ها و اقلام سفارش"""
    return {"users": [], "products": [], "orders": [], "order_items": []}


def _convert(value: str):
    """تبدیل مقادیر متنی دامپ SQL به مقادیر پایتون (NULL، عدد، رشته)"""
    value = value.strip()
    if value == 'NULL':
        return None
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("\\'", "'").replace('\\\\', '\\')
    if re.fullmatch(r'-?\d+', value):
        return int(value)
    if re.fullmatch(r'-?\d+\.\d+', value):
        return float(value)
    return value


def _parse_values(values_sql: str):
    """پارس مقادیر INSERT با در نظر گرفتن ویرگول و پرانتز داخل رشته‌ها"""
    rows, current, depth, chars = [], [], 0, values_sql
    in_string = False
    escaped = False
    buf = ''
    for ch in chars:
        if in_string:
            buf += ch
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == "'":
                in_string = False
            continue
        if ch == "'":
            in_string = True
            buf += ch
            continue
        if ch == '(':
            depth += 1
            if depth == 1:
                current = []
                buf = ''
                continue
        if ch == ')':
            depth -= 1
            if depth == 0:
                current.append(buf)
                rows.append([_convert(part) for part in _split_top(buf)])
                buf = ''
                continue
        buf += ch
    return rows


def _split_top(values: str):
    """جداسازی مقادیر ردیف در سطح بالا (بدون شمارش ویرگول داخل رشته)"""
    parts, buf, in_string, escaped = [], '', False, False
    for ch in values:
        if in_string:
            buf += ch
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == "'":
                in_string = False
            continue
        if ch == "'":
            in_string = True
            buf += ch
            continue
        if ch == ',':
            parts.append(buf)
            buf = ''
            continue
        buf += ch
    parts.append(buf)
    return parts


def _parse_insert(line: str):
    """استخراج جدول، ستون‌ها و ردیف‌ها از دستور INSERT دامپ"""
    match = INSERT_RE.match(line.strip())
    if not match:
        return None, [], []
    table, col_sql, values_sql = match.groups()
    columns = [c.strip().strip('`') for c in col_sql.split(',')]
    return table, columns, _parse_values(values_sql)


def _import_dump(store: dict) -> bool:
    """خواندن database/nova_full.sql و پر کردن فروشگاه در اولین اجرا"""
    if not os.path.isfile(DUMP_PATH):
        return False
    with open(DUMP_PATH, 'r', encoding='utf-8') as f:
        for line in f:
            table, columns, rows = _parse_insert(line)
            if not table or table not in store:
                continue
            for row in rows:
                if len(row) != len(columns):
                    continue
                record = dict(zip(columns, row))
                store[table].append(record)
    return True


def _load():
    """خواندن فروشگاه از فایل JSON؛ اگر نبود از دامپ SQL ساخته می‌شود"""
    if os.path.isfile(DB_FILE):
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    store = _empty()
    _import_dump(store)
    os.makedirs(DATA_DIR, exist_ok=True)
    _save(store)
    return store


def _save(store: dict) -> None:
    """ذخیره اتمیک فروشگاه در فایل JSON"""
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = DB_FILE + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(store, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, DB_FILE)


def next_id(records: list) -> int:
    """بزرگ‌ترین id موجود + ۱"""
    return max((r['id'] for r in records if isinstance(r.get('id'), int)), default=0) + 1


def read_store() -> dict:
    with lock:
        return _load()


def write_store(store: dict) -> None:
    with lock:
        _save(store)
