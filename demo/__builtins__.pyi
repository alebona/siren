# Added by Siren: tells Pylance and Pyright that siren() is a builtin
# (Siren's runtime makes it one at run time), so calls without an import
# aren't flagged as undefined.
from typing import Any, TypeVar

_SirenT = TypeVar("_SirenT")

class _Siren:
    def __call__(self, value: _SirenT = ..., *args: Any, **kwargs: Any) -> _SirenT: ...
    def __getattr__(self, name: str) -> Any: ...

siren: _Siren
