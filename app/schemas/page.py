"""Respuesta paginada genérica."""

from math import ceil

from pydantic import BaseModel


class Page[T](BaseModel):
    """Página de resultados: `{"items": [...], "total": 42, "page": 1, "size": 20, "pages": 3}`."""

    items: list[T]
    total: int
    page: int
    size: int
    pages: int

    @classmethod
    def create(cls, items: list[T], total: int, page: int, size: int) -> "Page[T]":
        return cls(items=items, total=total, page=page, size=size, pages=ceil(total / size))
