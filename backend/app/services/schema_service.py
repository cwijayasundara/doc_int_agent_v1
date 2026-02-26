"""Dynamic schema registry for PE document types."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from ..core import PE_SCHEMA_REGISTRY


class SchemaService:
    """Provides schema lookup and introspection for PE document types."""

    def __init__(self) -> None:
        self._registry: dict[str, type[BaseModel]] = dict(PE_SCHEMA_REGISTRY)

    def get_schema(self, doc_type: str) -> type[BaseModel] | None:
        """Return the Pydantic schema for *doc_type*, or None."""
        return self._registry.get(doc_type)

    def list_schemas(self) -> dict[str, dict]:
        """Return all registered schemas with their field descriptions."""
        result: dict[str, dict] = {}
        for doc_type, schema_cls in self._registry.items():
            fields_info: dict[str, Any] = {}
            for name, field in schema_cls.model_fields.items():
                fields_info[name] = {
                    "type": str(field.annotation) if field.annotation else "Any",
                    "description": field.description or "",
                    "required": field.is_required(),
                }
            result[doc_type] = {
                "schema_name": schema_cls.__name__,
                "fields": fields_info,
            }
        return result

    def get_schema_fields(self, doc_type: str) -> list[dict]:
        """Return a list of field descriptors for *doc_type*."""
        schema_cls = self._registry.get(doc_type)
        if schema_cls is None:
            return []
        fields: list[dict] = []
        for name, field in schema_cls.model_fields.items():
            fields.append({
                "name": name,
                "type": str(field.annotation) if field.annotation else "Any",
                "description": field.description or "",
                "required": field.is_required(),
            })
        return fields
