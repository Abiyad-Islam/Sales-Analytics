"""Work out which column in an uploaded file plays which role (date, revenue, customer, ...)."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import pandas as pd

from .parsing import make_date_parser, parse_number


@dataclass(frozen=True)
class Role:
    key: str
    label: str
    kind: str  # "date" | "num" | "text"
    terms: tuple
    exclude: tuple = ()
    required: bool = False


ROLES: tuple[Role, ...] = (
    Role("date", "Order date", "date",
         ("order date", "date", "invoice date", "transaction date", "sale date", "sales date", "purchase date",
          "order datetime", "created at", "timestamp", "datetime", "orderdate", "invoicedate", "day"),
         ("ship", "delivery", "due", "birth", "update", "expiry"), required=True),
    Role("revenue", "Revenue / sales amount", "num",
         ("revenue", "sales", "net sales", "total sales", "sales amount", "sale amount", "amount", "total amount",
          "line total", "total", "order total", "gross sales", "net revenue", "turnover", "order value", "value",
          "total price", "extended price", "subtotal"),
         ("cost", "cogs", "profit", "margin", "discount", "tax", "qty", "quantity", "unit", "target", "quota", "id",
          "count", "shipping", "rep", "person", "channel", "manager", "region", "agent", "date", "method", "type",
          "territory", "office")),
    Role("quantity", "Quantity", "num",
         ("quantity", "qty", "units", "units sold", "quantity ordered", "unit sold", "order quantity", "volume",
          "pieces"),
         ("price", "cost", "id", "amount")),
    Role("unitPrice", "Unit price", "num",
         ("unit price", "price", "price each", "price per unit", "unitprice", "selling price", "list price",
          "sale price", "msrp", "rate"),
         ("cost", "total", "id", "discount")),
    Role("profit", "Profit", "num",
         ("profit", "gross profit", "net profit", "profit amount", "margin", "gross margin"),
         ("%", "pct", "percent", "ratio")),
    Role("cost", "Cost", "num",
         ("unit cost", "cost", "total cost", "cogs", "cost price", "cost of goods", "product cost"),
         ("shipping", "id", "freight", "center")),
    Role("discount", "Discount", "num",
         ("discount", "discount rate", "discount %", "discount pct", "discount amount", "disc"), ("id", "code")),
    Role("orderId", "Order ID", "text",
         ("order id", "order number", "order no", "invoice no", "invoice number", "invoice id", "invoice",
          "transaction id", "receipt id", "receipt", "order", "orderid", "invoiceno", "order ref"),
         ("date", "qty", "quantity", "total", "amount", "priority", "status", "line", "type", "channel", "value",
          "method")),
    Role("customer", "Customer", "text",
         ("customer id", "customer", "client id", "client", "customer name", "account id", "account", "buyer",
          "customer number", "customerid", "member id", "user id", "client name", "account name"),
         ("segment", "type", "city", "country", "state", "region", "age", "gender", "count", "manager", "since")),
    Role("category", "Category", "text",
         ("category", "product category", "sub category", "subcategory", "department", "product line", "family",
          "product type", "segment", "type", "class", "group"),
         ("id", "price", "cost", "customer type", "order type", "payment")),
    Role("product", "Product", "text",
         ("product", "product name", "item", "item name", "sku", "product id", "description", "stockcode",
          "stock code", "item description", "model", "service"),
         ("category", "line", "type", "price", "cost", "qty", "quantity", "group", "family")),
    Role("region", "Region / location", "text",
         ("region", "territory", "country", "state", "market", "city", "store", "location", "branch", "area",
          "zone", "province"),
         ("postal", "zip", "id")),
    Role("channel", "Channel", "text",
         ("channel", "sales channel", "order channel", "source", "platform", "ship mode", "order type", "medium",
          "payment method"),
         ("id",)),
    Role("rep", "Sales rep", "text",
         ("sales rep", "salesperson", "sales person", "rep", "sales agent", "agent", "account manager", "seller",
          "employee", "owner", "sales manager", "rep name"),
         ("id",)),
)
ROLE_BY_KEY = {r.key: r for r in ROLES}


def norm(h) -> str:
    s = "" if h is None else str(h).lower()
    s = re.sub(r"[_\-./#()]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def term_score(nh: str, role: Role) -> float:
    if any(ex in nh for ex in role.exclude):
        return 0.0
    best = 0.0
    for i, t in enumerate(role.terms):
        s = 0.0
        if nh == t:
            s = 100 - i
        elif re.search(r"(^| )" + re.escape(t) + r"( |$)", nh):
            s = 50 - i - (len(nh) - len(t)) * 0.4
        best = max(best, s)
    return best


@dataclass
class ColumnProfile:
    name: str
    normalized: str
    numeric_share: float
    date_share: float
    distinct: int
    filled: int


def _is_blank(v) -> bool:
    if v is None:
        return True
    if isinstance(v, float) and math.isnan(v):
        return True
    return isinstance(v, str) and not v.strip()


def profile_columns(df: pd.DataFrame, sample_size: int = 500) -> list[ColumnProfile]:
    sample = df.head(sample_size)
    out = []
    for h in df.columns:
        vals = [v for v in sample[h].tolist() if not _is_blank(v)]
        n = len(vals) or 1
        dp = make_date_parser(vals)
        num_ok = sum(1 for v in vals if not math.isnan(parse_number(v)))
        date_ok = sum(
            1 for v in vals
            if (isinstance(v, str) or hasattr(v, "year")) and not isinstance(v, (int, float)) and dp(v) is not None
        )
        out.append(ColumnProfile(str(h), norm(h), num_ok / n, date_ok / n, len({str(v) for v in vals}), len(vals)))
    return out


@dataclass
class Detection:
    mapping: dict = field(default_factory=dict)
    profile: list = field(default_factory=list)


def detect_columns(df: pd.DataFrame) -> Detection:
    prof = profile_columns(df)
    cands = []
    for role in ROLES:
        for p in prof:
            s = term_score(p.normalized, role)
            if s <= 0 or p.filled == 0:
                continue
            if role.kind == "date" and p.date_share < 0.6:
                continue
            if role.kind == "num" and (p.numeric_share < 0.6 or p.date_share > 0.6):
                continue
            if role.kind == "text" and p.distinct < 2 and role.key != "customer":
                continue
            cands.append((s, role.key, p.name))
    cands.sort(key=lambda c: -c[0])
    mapping, used = {}, set()
    for _, key, name in cands:
        if key not in mapping and name not in used:
            mapping[key] = name
            used.add(name)
    if "date" not in mapping:
        fallback = sorted((p for p in prof if p.name not in used and p.date_share >= 0.8), key=lambda p: -p.date_share)
        if fallback:
            mapping["date"] = fallback[0].name
    for r in ROLES:
        mapping.setdefault(r.key, None)
    return Detection(mapping, prof)
