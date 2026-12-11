"""
Nexus Invoice OCR — FastAPI Server Principal
Serve a API REST (/api/v1/*) e o frontend Fintech/ERP (/docs) em http://127.0.0.1:8000.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .exporter import export_batch
from .ocr_engine import extract_invoice
from .review_queue import ReviewQueueRepository

load_dotenv()

app = FastAPI(
    title="Nexus Invoice OCR API",
    description="Sistema Inteligente de Processamento e Auditoria de Faturas (OCR Multimodal + Validacao Matematica + Fila de Revisao Humana)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

repo = ReviewQueueRepository()


class DecisionRequest(BaseModel):
    actor: str = "Analista Financeiro"
    reason: str = Field(default="Validado manualmente na fila de revisao", min_length=3)


class PatchInvoiceRequest(BaseModel):
    actor: str = "Analista Financeiro"
    fornecedor_cnpj_cpf: str | None = None
    data_emissao: str | None = None
    data_vencimento: str | None = None
    subtotal_itens: Any = None
    valor_total_declarado: Any = None
    desconto: Any = None
    frete: Any = None
    itens: list[dict[str, Any]] | None = None
    impostos: dict[str, Any] | None = None
    human_verified_fields: bool = False


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "nexus-invoice-ocr",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "ollama_url": os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        "summary": repo.get_summary(),
    }


@app.post("/api/v1/extract")
async def upload_and_extract(
    file: UploadFile = File(...),
    gemini_api_key: str | None = Form(default=None),
    preferred_provider: str | None = Form(default=None),
) -> dict[str, Any]:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Arquivo vazio.")
    if len(raw) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Arquivo excede o limite de 15 MB.")

    result = extract_invoice(
        file_bytes=raw,
        filename=file.filename or "fatura.jpg",
        api_key_override=gemini_api_key,
        preferred_provider=preferred_provider,
    )
    record = repo.add_invoice(
        invoice=result.invoice,
        filename=file.filename or "fatura.jpg",
        provider_used=result.provider_used,
        processing_time_ms=result.processing_time_ms,
    )
    return {
        "record": record.model_dump(mode="json"),
        "fallback_chain": result.fallback_chain,
        "ocr_warnings": result.warnings,
    }


@app.get("/api/v1/queue")
def list_queue(
    status: str | None = Query(default=None),
    tier: str | None = Query(default=None),
) -> dict[str, Any]:
    records = repo.list_invoices(status=status, tier=tier)
    return {
        "summary": repo.get_summary(),
        "items": [r.model_dump(mode="json") for r in records],
    }


@app.get("/api/v1/queue/{record_id}")
def get_record(record_id: str) -> dict[str, Any]:
    rec = repo.get(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Fatura nao encontrada.")
    return rec.model_dump(mode="json")


@app.patch("/api/v1/queue/{record_id}")
def patch_record(record_id: str, body: PatchInvoiceRequest) -> dict[str, Any]:
    rec = repo.patch_and_reaudit(record_id, body.model_dump(exclude_none=True), actor=body.actor)
    if not rec:
        raise HTTPException(status_code=404, detail="Fatura nao encontrada.")
    return rec.model_dump(mode="json")


@app.post("/api/v1/queue/{record_id}/approve")
def approve_record(record_id: str, body: DecisionRequest) -> dict[str, Any]:
    rec = repo.approve(record_id, actor=body.actor, reason=body.reason)
    if not rec:
        raise HTTPException(status_code=404, detail="Fatura nao encontrada.")
    return rec.model_dump(mode="json")


@app.post("/api/v1/queue/{record_id}/reject")
def reject_record(record_id: str, body: DecisionRequest) -> dict[str, Any]:
    rec = repo.reject(record_id, actor=body.actor, reason=body.reason)
    if not rec:
        raise HTTPException(status_code=404, detail="Fatura nao encontrada.")
    return rec.model_dump(mode="json")


@app.post("/api/v1/samples/reset")
def reset_samples() -> dict[str, Any]:
    records = repo.reset_samples()
    return {"summary": repo.get_summary(), "items": [r.model_dump(mode="json") for r in records]}


@app.get("/api/v1/export")
def export_invoices(
    fmt: Literal["json", "csv", "xlsx"] = Query(default="csv"),
    status: str | None = Query(default="APROVADA"),
) -> Response:
    records = repo.list_invoices(status=None if status == "ALL" else status)
    content, mime, filename = export_batch(records, fmt=fmt)
    return Response(
        content=content,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# Serve /docs (mesma interface publicada no GitHub Pages)
DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
if DOCS_DIR.exists():
    app.mount("/", StaticFiles(directory=str(DOCS_DIR), html=True), name="docs")
