"""Dependencias HTTP compartidas por los routers."""

from fastapi import Query


class PaginationParams:
    """Parámetros `page` y `size` de los listados paginados."""

    def __init__(
        self,
        page: int = Query(1, ge=1, description="Número de página (desde 1)"),
        size: int = Query(20, ge=1, le=100, description="Elementos por página (1-100)"),
    ) -> None:
        self.page = page
        self.size = size
