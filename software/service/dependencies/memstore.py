from abc import ABC, abstractmethod
from typing import Literal, Protocol

from fastapi import FastAPI
from typing import Generic, TypeVar


T = TypeVar('T')


class MemoryStore(ABC, Generic[T]):
    """Abstract base class for in-memory data stores"""

    @abstractmethod
    def get_key(self, key: str) -> str | int | float | bool | None:
        """caller's responsibility to decode non-primitive value like list, dict from str"""
        pass

    @abstractmethod
    def set_key(self, key: str, value: str | int | float | bool) -> None:
        """encode non-primitive value like list, dict to str before passing"""
        pass

    @abstractmethod
    def delete_key(self, key: str) -> None:
        pass

    @abstractmethod
    def acquire_lock(self, lock_key: str, ttl: int | None = None) -> Literal[False] | T:
        pass

    @abstractmethod
    def release_lock(self, lock: T) -> None:
        pass

    @abstractmethod
    def add_to_set(self, set_key: str, value: str | int | float | bool) -> None:
        pass

    @abstractmethod
    def remove_from_set(self, set_key: str, value: str | int | float | bool) -> None:
        pass

    @abstractmethod
    def is_member_of_set(self, set_key: str, value: str) -> bool:
        pass

    @abstractmethod
    def get_set_members(self, set_key: str) -> set[str | int | float | bool] | None:
        pass

    @abstractmethod
    def add_to_map(
        self, map_key: str, field: str, value: str | int | float | bool
    ) -> None:
        pass

    @abstractmethod
    def remove_from_map(self, map_key: str, field: str) -> None:
        pass

    @abstractmethod
    def get_map_field(
        self, map_key: str, field: str
    ) -> str | int | float | bool | None:
        pass

    @abstractmethod
    def get_map_fields(
        self, map_key: str
    ) -> dict[str, str | int | float | bool] | None:
        pass


class MemoryStoreFactory(Protocol):
    def __call__(self) -> MemoryStore: ...


def get_memstore(app: FastAPI):
    if not hasattr(app.state, 'memstore'):
        raise RuntimeError('MemoryStore not initialized')

    memstore = app.state.memstore
    if not isinstance(memstore, MemoryStore):
        raise RuntimeError('Invalid MemoryStore instance')

    return memstore
