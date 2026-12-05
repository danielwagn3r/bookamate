"""Every public class, function and method of ``bookamate`` has a docstring.

ruff's pydocstyle rules (D1) skip modules whose name starts with an underscore, and
the public API lives in such modules (``_async/client.py``, ``_errors.py``). This test
covers them: a name without a leading underscore needs a docstring wherever it is
defined. Formatting is ruff's job; this only checks that a docstring exists.
"""

import importlib
import inspect
import pkgutil
from collections.abc import Iterator
from types import ModuleType
from typing import cast

import bookamate


def _modules() -> Iterator[ModuleType]:
    yield bookamate
    for info in pkgutil.walk_packages(bookamate.__path__, prefix="bookamate."):
        yield importlib.import_module(info.name)


def _public(name: str) -> bool:
    return not name.startswith("_")


def _function_of(attribute: object) -> object:
    """Return the function behind a class attribute, else the attribute itself.

    That is a property's getter, or the function of a class or static method.
    """
    if isinstance(attribute, property):
        return attribute.fget
    if isinstance(attribute, classmethod | staticmethod):
        # Only the docstring matters here, not the function's signature.
        return cast(object, attribute.__func__)  # pyright: ignore[reportUnknownMemberType]
    return attribute


def _undocumented() -> Iterator[str]:
    for module in _modules():
        for name, member in vars(module).items():
            if not _public(name) or getattr(member, "__module__", None) != module.__name__:
                continue  # private, or imported from elsewhere
            if not (inspect.isclass(member) or inspect.isfunction(member)):
                continue
            # Its own docstring: inspect.getdoc would fall back to a base class's.
            if not (member.__doc__ if inspect.isfunction(member) else vars(member).get("__doc__")):
                yield f"{module.__name__}.{name}"
            if inspect.isclass(member):
                for attribute, value in vars(member).items():
                    function = _function_of(value)
                    if _public(attribute) and inspect.isfunction(function) and not function.__doc__:
                        yield f"{module.__name__}.{name}.{attribute}"


def test_every_public_name_has_a_docstring() -> None:
    assert list(_undocumented()) == []
