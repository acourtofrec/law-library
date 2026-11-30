"""Shared column types."""
import enum

from sqlalchemy import Enum


def str_enum(e: type[enum.Enum], name: str) -> Enum:
    """Store enums as checked VARCHAR so new values need no Postgres type change."""
    return Enum(
        e,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=40,
        values_callable=lambda x: [m.value for m in x],
        validate_strings=True,
    )
