"""Identidad de personas: comparación votante/candidato en un solo lugar.

Hoy se compara por email normalizado. Si se quitara `Candidate.email`
(Plan B), solo habría que cambiar este archivo para comparar por nombre.
"""


def normalize_email(email: str) -> str:
    """Devuelve el email sin espacios al inicio/fin y en minúsculas."""
    return email.strip().lower()
