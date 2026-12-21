"""Value-semantics wrappers used to emulate C# ref/out parameters in Python."""
from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class Ref(Generic[T]):
    """A parameter that receives an initial value and returns an updated value."""

    __slots__ = ("value",)

    def __init__(self, value: T) -> None:
        self.value = value


class Out(Generic[T]):
    """A parameter that must be assigned before a successful return."""

    __slots__ = ("_value", "_assigned")

    def __init__(self) -> None:
        self._value: T | None = None
        self._assigned = False

    @property
    def value(self) -> T:
        if not self._assigned:
            raise RuntimeError("Out parameter has not been assigned.")
        return self._value  # type: ignore[return-value]

    @value.setter
    def value(self, value: T) -> None:
        self._value = value
        self._assigned = True

    @property
    def assigned(self) -> bool:
        return self._assigned


class OutputNotAssigned(Exception):
    """Raised when an Out parameter is not assigned before returning."""


__all__ = ["Ref", "Out", "OutputNotAssigned"]
