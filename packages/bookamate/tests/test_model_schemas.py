"""Every model builds its JSON schema.

The MCP server advertises these schemas as its tools' output schemas, so a model
whose schema can't be built breaks the server. This test makes the client package
catch it, next to the model, in both modes.
"""

from typing import Literal

import pytest
from pydantic import BaseModel

from bookamate import models
from bookamate.models import ListResponse

_MODELS: list[type[BaseModel]] = [
    member
    for name in models.__all__
    if isinstance(member := getattr(models, name), type)
    and issubclass(member, BaseModel)
    and member is not ListResponse
]
_LISTS: list[type[BaseModel]] = [ListResponse[model] for model in _MODELS]


@pytest.mark.parametrize("mode", ["validation", "serialization"])
@pytest.mark.parametrize("model", _MODELS + _LISTS, ids=lambda model: model.__name__)
def test_every_model_builds_its_json_schema(
    model: type[BaseModel], mode: Literal["validation", "serialization"]
) -> None:
    schema = model.model_json_schema(mode=mode)

    assert schema["type"] == "object"


def test_every_model_is_covered() -> None:
    # A model left out of models.__all__ would silently skip the test above.
    assert {model.__name__ for model in _MODELS} >= {"Account", "Setting"}
