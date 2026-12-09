"""Bounded tabular input. Only the original, digest-bound bytes can be confirmed."""

import csv
import io
import re
import zipfile
import zlib
from datetime import datetime
from xml.etree import ElementTree as ET

from pydantic import ValidationError
from sqlalchemy import text

from .cells import formula_prefix
from .factory import Master, Order, event, kinds, one, rows

MAX_EXPANDED = 25 * 1024 * 1024
ORDER_FIELDS = ["order_no", "product", "station", "customer", "quantity", "due_at"]


def check(ok):
    if not ok:
        raise ValueError("Invalid workbook")


def strings(node):
    return "".join(t.text or "" for t in node.iterfind(".//{*}t"))


def workbook(data):
    shared = []
    sheets = []
    book = False
    budget = MAX_EXPANDED
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        check(len(names) <= 1000 and len(names) == len(set(names)))
        for info in archive.infolist():
            name = info.filename.lower()
            check(not info.flag_bits & 1 and info.compress_type in (0, 8))
            check(not name.endswith(".bin") and "externallinks/" not in name)
            with archive.open(info) as stream:
                raw = stream.read(budget + 1)
            budget -= len(raw)
            check(budget >= 0)
            if not name.endswith((".xml", ".rels")):
                continue
            xml = raw.decode("utf-8-sig")
            check("<!" not in xml and "\0" not in xml)
            root = ET.fromstring(xml)
            for node in root.iter():
                check(
                    node.tag.split("}")[-1]
                    not in ("f", "externalReference", "formula", "definedName")
                )
                check(node.get("TargetMode", "").lower() != "external")
                check("vbaproject" not in node.get("Type", "").lower())
                # SheetJS declares a default for .bin even without binary parts.
                # Every actual .bin entry is rejected above, independently of this map.
                unused_binary_default = (
                    name == "[content_types].xml"
                    and node.tag.split("}")[-1] == "Default"
                    and node.get("Extension", "").lower() == "bin"
                )
                if not unused_binary_default:
                    content_type = node.get("ContentType", "").lower()
                    check(
                        "macroenabled" not in content_type
                        and "vbaproject" not in content_type
                    )
            if name == "xl/workbook.xml":
                check(len(root.findall(".//{*}sheet")) == 1)
                book = True
            elif name == "xl/sharedstrings.xml":
                shared = [strings(x) for x in root.findall("{*}si")]
            elif re.fullmatch("xl/worksheets/[^/]+.xml", name):
                sheets.append(root)
    check(book and len(sheets) == 1)
    sheet = sheets[0]
    remaining = MAX_EXPANDED
    previous = 0
    for row in sheet.iterfind("./{*}sheetData/{*}row"):
        number = int(row.get("r", str(previous + 1)))
        check(previous < number)
        if number > 10001:
            yield number, []
            return
        previous = number
        values = []
        for cell in row.findall("{*}c"):
            address = re.fullmatch(r"([A-Z]{1,2})([0-9]+)", cell.get("r", ""))
            if not address or int(address[2]) != number:
                raise ValueError
            index = 0
            for letter in address[1]:
                index = index * 26 + ord(letter) - 64
            check(len(values) < index <= 50)
            kind = cell.get("t", "n")
            check(kind in ("s", "inlineStr", "str", "n", "d"))
            value = cell.findtext("{*}v", "")
            if kind == "s":
                check(value.isdecimal())
                value = shared[int(value)]
            if kind == "inlineStr":
                value = strings(cell)
            remaining -= len(value)
            check(remaining >= 0)
            values.extend([""] * (index - len(values) - 1) + [value])
        yield number, values


def issue(row: int, column: str, code: str) -> dict[str, int | str]:
    return {"row": row, "column": column, "code": code}


def parse(data, fmt, kind):
    expected = ORDER_FIELDS if kind == "orders" else ["code", "name"]
    source = (
        workbook(data)
        if fmt == "xlsx"
        else enumerate(
            csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True),
            1,
        )
    )
    headers = None
    records = []
    problems = []
    for number, values in source:
        if number > 10001 or len(values) > 50:
            return [], [issue(number, "", "LIMIT")]
        values = [x.strip() for x in values]
        if headers is None:
            if sorted(values) != sorted(expected):
                return [], [issue(number, "", "HEADERS")]
            headers = values
            continue
        if len(values) != len(headers):
            problems.append(issue(number, "", "WIDTH"))
            continue
        record = dict(zip(headers, values))
        for key, value in record.items():
            if not value or "\0" in value or formula_prefix(value):
                problems.append(issue(number, key, "INVALID_CELL"))
        records.append((number, record))
    if not records and not problems:
        problems.append(issue(1, "", "EMPTY"))
    return records, problems


def preview(c, t, data, fmt, kind):
    try:
        records, issues = parse(data, fmt, kind)
    except UnicodeDecodeError:
        return [], [
            issue(1, "", "CSV_INVALID_ENCODING" if fmt == "csv" else "INVALID_FILE")
        ]
    except (
        ValueError,
        IndexError,
        ET.ParseError,
        zipfile.BadZipFile,
        csv.Error,
        zlib.error,
        EOFError,
        NotImplementedError,
    ):
        return [], [issue(1, "", "INVALID_FILE")]
    if issues:
        return [], issues
    orders = kind == "orders"
    key, table = ("order_no", "work_orders") if orders else ("code", kind)
    codes = [r[key] for _, r in records]
    seen = {
        r[key]
        for r in rows(
            c,
            f"select {key} from {table} where tenant_id=:t and {key}=any(:codes)",
            t=t,
            codes=codes,
        )
    }
    refs = {}
    if orders:
        for name, column in kinds.items():
            field = column[:-3]
            refs[field] = {
                r["code"]: r["id"]
                for r in rows(
                    c,
                    f"select code,id from {name} where tenant_id=:t and active and code=any(:codes) order by id for share",
                    t=t,
                    codes=[r[field] for _, r in records],
                )
            }
    valid = []
    for n, r in records:
        if r[key] in seen:
            issues.append(issue(n, key, "DUPLICATE"))
        seen.add(r[key])
        try:
            if orders:
                ids = {field + "_id": ref.get(r[field]) for field, ref in refs.items()}
                try:
                    due = datetime.fromisoformat(r["due_at"])
                except ValueError:
                    due = None
                qty = r["quantity"]
                valid.append(
                    Order.model_validate(
                        dict(
                            **ids,
                            order_no=r[key],
                            due_at=due,
                            quantity=int(qty)
                            if qty.isascii() and qty.isdecimal() and len(qty) <= 10
                            else None,
                        )
                    )
                )
            else:
                valid.append(Master.model_validate(r))
        except ValidationError as exc:
            for error in exc.errors():
                column = str(error["loc"][0])
                issues.append(
                    issue(
                        n,
                        column.removesuffix("_id"),
                        "REFERENCE" if column.endswith("_id") else "INVALID",
                    )
                )
    return valid, issues


def insert_batch(c, u, kind, records):
    for item in records:
        params = dict(t=u.tenant_id, **item.model_dump())
        if kind == "orders":
            new = one(
                c,
                """insert into work_orders(tenant_id,order_no,product_id,station_id,customer_id,quantity,due_at)
            values(:t,:order_no,:product_id,:station_id,:customer_id,:quantity,:due_at) returning *""",
                **params,
            )
            event(c, u, new, "create")
        else:
            c.execute(
                text(f"insert into {kind}(tenant_id,code,name) values(:t,:code,:name)"),
                params,
            )
