"""Compare the client's response models with the live probe (ADR 0009).

Reads ``docs/bookamat-api/live/latest/`` (written by ``probe_api.py``) and, for every
resource the client offers, compares its model with what bookamat answered on the
list and detail URL:

- GET bodies: fields bookamat sends that the model lacks, fields the model requires
  that bookamat doesn't always send, and fields whose type doesn't fit.
- OPTIONS ``actions`` (the write schema, only on resources that take writes): fields
  the model lacks, read-only or not, types that don't fit, and a ``max_length`` the
  model declares differently.

Each report, a single object, is compared with its GET body alone.

A writable field that no GET answer sends is write-only (OPTIONS can't say so), e.g. an
attachment's ``file``: if the model lacks it, it is named in a line of its own instead
of counted as a difference. Without GET answers it is compared like any other field.

Local files only; it sends no request.

The exit code is 1 if any model differs. A difference is either fixed in the model
or recorded as a Deviation in the resource's notes (``docs/bookamat-api/<resource>.md``).

Usage:
    uv run python scripts/check_models.py
"""

import argparse
import re
import sys
import types
from collections.abc import Set
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Literal, Union, cast, get_args, get_origin

from annotated_types import MaxLen
from bookamate import Client
from bookamate._sync._resource import ReadableResource, SingleObject
from bookamate.models._base import Response
from probe_layout import merge_page, read_page
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
PROBE = ROOT / "docs" / "bookamat-api" / "live" / "latest"
PACKAGE_PREFIX = re.compile(r"^[a-z]{2}/\d{4}/")

type Shape = Any


def resources() -> list[ReadableResource[Response]]:
    """Every resource on the client and on the Account view, found by type."""
    client = Client(username="check", api_key="check", base_url="http://localhost/")
    try:
        holders = [client, client.account("at", 2000)]
        return [
            value
            for holder in holders
            for value in vars(holder).values()
            if isinstance(value, ReadableResource)
        ]
    finally:
        client.close()


def reports() -> list[SingleObject[Response]]:
    """Every report of the Account view, found by type."""
    client = Client(username="check", api_key="check", base_url="http://localhost/")
    try:
        found = vars(client.account("at", 2000).reports).values()
        return [value for value in found if isinstance(value, SingleObject)]
    finally:
        client.close()


def load_probe(folder: Path) -> dict[str, dict[str, Any]]:
    """Every probed path, e.g. ``/user/settings/``, with its methods.

    Joins each page's files (``probe_layout.py``) back into its answers.
    """
    paths: dict[str, dict[str, Any]] = {}
    for page in sorted(path for path in folder.iterdir() if path.is_dir()):
        paths.update(merge_page(read_page(page)))
    return paths


def as_dict(value: Any) -> dict[str, Any] | None:
    """``value`` if it is a JSON object, else None."""
    return cast(dict[str, Any], value) if isinstance(value, dict) else None


def alternatives(shape: Shape) -> list[Shape]:
    """``shape`` itself, or each alternative of an ``anyOf``, flattened."""
    union = as_dict(shape)
    if union is not None and "anyOf" in union:
        return [item for alt in cast(list[Shape], union["anyOf"]) for item in alternatives(alt)]
    return [shape]


def objects_in(shape: Shape) -> list[dict[str, Shape]]:
    """The fields of each object alternative of ``shape``."""
    found: list[dict[str, Shape]] = []
    for alt in alternatives(shape):
        wrapper = as_dict(alt)
        fields = as_dict(wrapper.get("object")) if wrapper is not None else None
        if fields is not None:
            found.append(fields)
    return found


def item_shapes(probe: dict[str, dict[str, Any]], path: str) -> list[dict[str, Shape]]:
    """The object shapes bookamat answered with: list items and the detail object."""
    found: list[dict[str, Shape]] = []
    listing = as_dict(probe.get(f"/{path}", {}).get("GET")) or {}
    for page in objects_in(listing.get("body")):
        for result in alternatives(page.get("results")):
            wrapper = as_dict(result)
            if wrapper is not None and "list" in wrapper:
                found += objects_in(wrapper["list"])
    detail = as_dict(probe.get(f"/{path}{{id}}/", {}).get("GET")) or {}
    if detail.get("status") == 200:
        found += objects_in(detail.get("body"))
    return found


def write_schemas(probe: dict[str, dict[str, Any]], path: str) -> dict[str, dict[str, Any]]:
    """The fields of every write action OPTIONS announces on the list and detail URL."""
    fields: dict[str, dict[str, Any]] = {}
    for url in (f"/{path}", f"/{path}{{id}}/"):
        options = as_dict(probe.get(url, {}).get("OPTIONS")) or {}
        body = as_dict(options.get("body")) or {}
        for action in (as_dict(body.get("actions")) or {}).values():
            fields.update(cast(dict[str, dict[str, Any]], action))
    return fields


# Django REST Framework's metadata types, as the shapes ``fits`` knows.
DRF_TYPES: dict[str, Shape] = {
    "integer": "integer",
    "boolean": "boolean",
    "float": "number",
    "decimal": "string (decimal, 2 places)",
    "date": "string (date)",
    "datetime": "string (datetime)",
    "string": "string",
    "choice": "string",
    "email": "string",
    "url": "string",
    "slug": "string",
    "nested object": {"object": {}},
    "list": {"list": None},
}


def write_only(schema: dict[str, dict[str, Any]], shapes: list[dict[str, Shape]]) -> set[str]:
    """The writable fields of ``schema`` that no GET answer in ``shapes`` sends.

    OPTIONS has no mark for write-only fields (Django REST Framework's metadata knows
    only ``read_only``), e.g. an attachment's ``file``, which writes take and no read
    answers. Without GET answers nothing shows that a field is write-only: none.
    """
    if not shapes:
        return set()
    sent = {name for fields in shapes for name in fields}
    return {name for name, spec in schema.items() if not spec.get("read_only")} - sent


def compare_write(
    model: type[BaseModel],
    schema: dict[str, dict[str, Any]],
    write_only_fields: Set[str] = frozenset(),
) -> list[str]:
    """The differences between ``model`` and the write schema from OPTIONS.

    A field of ``write_only_fields`` the model lacks is no difference: reads don't
    send it. If the model has it, it is compared like any other.
    """
    lines: list[str] = []
    model_fields = model.model_fields
    for name, spec in schema.items():
        kind = spec.get("type", "?")
        access = "read-only" if spec.get("read_only") else "writable"
        if name not in model_fields:
            if name in write_only_fields:
                continue
            lines.append(f"  OPTIONS lists {name!r} ({kind}, {access}); the model lacks it")
            continue
        info = model_fields[name]
        shape = DRF_TYPES.get(kind)
        if shape is not None and not fits(info.annotation, shape):
            lines.append(
                f"  {name!r}: OPTIONS says {kind}, the model expects {_type_name(info.annotation)}"
            )
        declared = next((m.max_length for m in info.metadata if isinstance(m, MaxLen)), None)
        if declared is not None and declared != spec.get("max_length"):
            lines.append(
                f"  {name!r}: OPTIONS says max. length {spec.get('max_length')},"
                f" the model declares {declared}"
            )
    return sorted(lines)


def fits(annotation: Any, shape: Shape) -> bool:
    """Whether a value of ``shape`` validates as ``annotation``, coarsely."""
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        return any(fits(arg, shape) for arg in get_args(annotation))
    if shape == "null":
        return annotation is type(None) or annotation is Any
    if annotation is Any:
        return True
    if origin is Literal:
        return all(isinstance(arg, str) for arg in get_args(annotation)) and _is_string(shape)
    if origin is list:
        return isinstance(shape, dict) and "list" in shape
    if isinstance(annotation, type):
        if issubclass(annotation, BaseModel):
            return isinstance(shape, dict) and "object" in shape
        if issubclass(annotation, bool):
            return shape == "boolean"
        if issubclass(annotation, int):
            return shape == "integer"
        if issubclass(annotation, float):
            return shape in ("integer", "number")
        if issubclass(annotation, Decimal):
            return shape in ("integer", "number") or shape in (
                "string (decimal, 2 places)",
                "string (digits)",
            )
        if issubclass(annotation, datetime):
            return isinstance(shape, str) and shape.startswith("string (datetime")
        if issubclass(annotation, date):
            return shape == "string (date)"
        if issubclass(annotation, Enum):
            # An empty string is no code (bookamat sends "" where none is set).
            return (_is_string(shape) and shape != "string (empty)") or shape == "integer"
        if issubclass(annotation, str):
            return _is_string(shape)
    return True  # a type this check doesn't know: not reported


def _is_string(shape: Shape) -> bool:
    return isinstance(shape, str) and shape.startswith("string")


def compare(model: type[BaseModel], fields: dict[str, Shape]) -> list[str]:
    """The differences between ``model`` and one object shape, one line each."""
    lines: list[str] = []
    model_fields = model.model_fields
    for name in fields.keys() - model_fields.keys():
        lines.append(f"  bookamat sends {name!r} ({describe(fields[name])}); the model lacks it")
    for name, info in model_fields.items():
        if name not in fields:
            if info.is_required():
                lines.append(f"  the model requires {name!r}; bookamat doesn't send it")
            continue
        for alt in alternatives(fields[name]):
            if alt == "missing":
                if info.is_required():
                    lines.append(f"  the model requires {name!r}; bookamat sometimes omits it")
            elif not fits(info.annotation, alt):
                lines.append(
                    f"  {name!r}: bookamat sends {describe(alt)}, the model expects"
                    f" {_type_name(info.annotation)}"
                )
            else:
                lines += [
                    f"  {name}: {line.strip()}"
                    for nested, nested_fields in _nested(info.annotation, alt)
                    for line in compare(nested, nested_fields)
                ]
    return sorted(lines)


def _nested(annotation: Any, shape: Shape) -> list[tuple[type[BaseModel], dict[str, Shape]]]:
    """Each nested model of a field, with the object shapes bookamat sent for it.

    An object for a ``Model`` or ``Model | None`` field; the items' objects for a
    ``list[Model]`` field.
    """
    if get_origin(annotation) is list:
        wrapper = as_dict(shape) or {}
        shape = wrapper.get("list")
    args = get_args(annotation) or (annotation,)
    models = [arg for arg in args if isinstance(arg, type) and issubclass(arg, BaseModel)]
    return [(model, fields) for model in models for fields in objects_in(shape)]


def describe(shape: Shape) -> str:
    """Name ``shape``'s kind for the report: a JSON type, ``object``, ``list`` or a union."""
    wrapper = as_dict(shape)
    if wrapper is None:
        return str(shape)
    if "anyOf" in wrapper:
        return " | ".join(describe(alt) for alt in alternatives(shape))
    return next(iter(wrapper), "?")  # "object" or "list"


def _type_name(annotation: Any) -> str:
    return getattr(annotation, "__name__", None) or str(annotation)


def print_result(title: str, lines: list[str]) -> int:
    """Print how ``title`` compares; return the number of differences."""
    if lines:
        print(f"{title}:", *lines, sep="\n")
    else:
        print(f"{title}: matches")
    return len(lines)


def main() -> int:
    """Compare the models with the probe; return 1 if any differ, 2 without a probe."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--probe", type=Path, default=PROBE, help="probe folder to compare with")
    folder: Path = parser.parse_args().probe
    if not folder.is_dir():
        print(
            f"no probe in {folder}; the maintainer records one with scripts/probe_api.py",
            file=sys.stderr,
        )
        return 2
    probe = load_probe(folder)
    differences = 0
    for resource in resources():
        path = PACKAGE_PREFIX.sub("", resource.path)
        # Every list of the resource's items, e.g. bookings/open/, holds the same model.
        lists = [PACKAGE_PREFIX.sub("", other) for other in resource.list_paths]
        shapes = [shape for listed in lists for shape in item_shapes(probe, listed)]
        schema = write_schemas(probe, path)
        title = f"{', '.join(f'/{listed}' for listed in lists)} ({resource.model.__name__})"
        if not shapes and not schema:
            print(f"{title}: neither a GET body nor a write schema in the probe; not compared")
            continue
        write_only_fields = write_only(schema, shapes)
        lines = sorted(
            {line for fields in shapes for line in compare(resource.model, fields)}
            | set(compare_write(resource.model, schema, write_only_fields))
        )
        differences += print_result(title, lines)
        if write_only_fields:
            names = ", ".join(map(repr, sorted(write_only_fields)))
            print(f"  write-only per OPTIONS and GET: {names}")
    for report in reports():
        path = PACKAGE_PREFIX.sub("", report.path)
        title = f"/{path} ({report.model.__name__})"
        answer = as_dict(probe.get(f"/{path}", {}).get("GET")) or {}
        shapes = objects_in(answer.get("body")) if answer.get("status") == 200 else []
        if not shapes:
            print(f"{title}: not in the probe; not compared")
            continue
        lines = sorted({line for fields in shapes for line in compare(report.model, fields)})
        differences += print_result(title, lines)
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main())
