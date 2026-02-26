"""Schema management endpoints for PE document extraction schemas."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...dependencies import get_schema_service
from ....services import SchemaService

router = APIRouter()


@router.get("/")
async def list_schemas(schema_svc: SchemaService = Depends(get_schema_service)):
    """List all available extraction schemas with descriptions."""
    all_schemas = schema_svc.list_schemas()
    return {
        doc_type: {
            "schema_name": info["schema_name"],
            "field_count": len(info["fields"]),
        }
        for doc_type, info in all_schemas.items()
    }


@router.get("/{schema_name}")
async def get_schema_fields(
    schema_name: str,
    schema_svc: SchemaService = Depends(get_schema_service),
):
    """Get field definitions for a specific schema."""
    fields = schema_svc.get_schema_fields(schema_name)
    if not fields:
        raise HTTPException(status_code=404, detail=f"Schema '{schema_name}' not found")
    return fields


@router.get("/{schema_name}/preview")
async def preview_schema(
    schema_name: str,
    schema_svc: SchemaService = Depends(get_schema_service),
):
    """Preview what would be extracted for a given document type."""
    schema_cls = schema_svc.get_schema(schema_name)
    if schema_cls is None:
        raise HTTPException(status_code=404, detail=f"Schema '{schema_name}' not found")

    fields = schema_svc.get_schema_fields(schema_name)
    return {
        "schema_name": schema_cls.__name__,
        "document_type": schema_name,
        "fields": fields,
        "example": {f["name"]: f"<{f['type']}>" for f in fields},
    }
