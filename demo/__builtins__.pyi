# Tells Pylance that siren() is a builtin (Siren's runtime makes it one),
# so calls without an import aren't underlined when this folder is opened.
from typing import Any, TypeVar

_T = TypeVar("_T")

def siren(value: _T = ..., *args: Any, **kwargs: Any) -> _T: ...
