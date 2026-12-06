import re
from collections.abc import Iterator

from app.knowledge.standards import Pack, StandardField, fields_for, matched

DIMENSIONS = {
    "product": ["product", "sku", "款号", "产品编号"],
    "lot": ["lot", "批次"],
    "color": ["color", "colour", "颜色"],
    "size": ["size", "尺码"],
    "site": ["site", "厂区"],
}


def extract(pack: Pack, markdown: str) -> Iterator[tuple]:
    fields = fields_for(pack)
    by_label = {
        label.casefold(): field
        for field, _ in fields.values()
        for label in [field.name, *field.aliases, field.field_id]
    }
    dimensions = {label: key for key, labels in DIMENSIONS.items() for label in labels}
    labels = sorted(by_label.keys() | dimensions.keys(), key=len, reverse=True)
    label_pattern = re.compile(
        r"(?<!\w)(" + "|".join(map(re.escape, labels)) + r")\s*\**[:：]\**\s*",
        re.IGNORECASE,
    )
    scope: dict[str, str] = {}
    for number, quote in enumerate(markdown.splitlines(), start=1):
        line = quote.strip().strip("*").strip()
        if line.startswith("|"):
            cells = line.strip("|").split("|")
            pairs = [cells] if len(cells) == 2 else []
        else:
            # Layout parsers sometimes merge several label/value lines into one paragraph.
            parts = label_pattern.split(line)
            pairs = list(zip(parts[1::2], parts[2::2], strict=True))
        found = set()
        for raw_label, raw_value in pairs:
            label, value = raw_label.strip("* ").casefold(), raw_value.strip("* ")
            if not value:
                continue
            if label in dimensions:
                dimension = dimensions[label]
                if dimension == "product":
                    scope = {k: v for k, v in scope.items() if k == "site"}
                if dimension == "site":
                    scope.clear()
                if dimension == "color":
                    scope.pop("size", None)
                scope[dimension] = value[:200]
            field = by_label.get(label)
            if field:
                try:
                    parsed = field.parse(value)
                except ValueError:
                    continue
                yield field, field_scope(field, scope), parsed, number, quote
                found.add(field.field_id)
        for field_id, vocabulary in (
            ("common.category", pack.categories),
            ("common.application", pack.applications),
        ):
            hits = [name for name, aliases in vocabulary.items() if matched(line, aliases)]
            if len(hits) == 1 and field_id not in found:
                field = fields[field_id][0]
                yield field, field_scope(field, scope), hits[0], number, quote


def field_scope(field: StandardField, context: dict[str, str]) -> dict[str, str]:
    if "company" in field.applicability:
        return {}
    keys = set(field.applicability)
    if keys != {"site"}:
        keys.add("product")
    return {k: v for k, v in context.items() if k in keys}


def answer_scope(field: StandardField, supplied: dict[str, str]) -> dict[str, str]:
    if field_scope(field, supplied) != supplied:
        raise ValueError("The supplied scope includes dimensions outside this field standard")
    return supplied
