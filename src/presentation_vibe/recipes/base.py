"""Recipe interface.

To add a recipe, create ``recipes/<name>.py``::

    class Params(RecipeParams):
        start: float = Field(0.0, description="...")

    @RECIPES.register
    class MyRecipe(Recipe):
        '''One-line summary.'''
        name = "my-recipe"
        Params = Params
        inputs = {"audio": "a .wav file in data/"}      # {} for synthetic assets

        def run(self, params, inputs, output):          # inputs: {name: Path}
            ...                                          # write exactly `output`
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, ConfigDict


class RecipeParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Recipe:
    name: ClassVar[str]
    Params: ClassVar[type[RecipeParams]] = RecipeParams
    #: input name -> description; values in the manifest are paths (usually data/...)
    inputs: ClassVar[dict[str, str]] = {}

    def run(self, params: RecipeParams, inputs: dict[str, Path], output: Path) -> None:
        raise NotImplementedError
