"""Tipos de campo compartidos por los esquemas."""

from typing import Annotated

from pydantic import AfterValidator, BeforeValidator, EmailStr, Field


def _quitar_espacios(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


PersonName = Annotated[str, Field(min_length=1, max_length=100)]

# Email válido, sin espacios al inicio/fin y en minúsculas: así se guarda y se compara.
NormalizedEmail = Annotated[EmailStr, BeforeValidator(_quitar_espacios), AfterValidator(str.lower)]
