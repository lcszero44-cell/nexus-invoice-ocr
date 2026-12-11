"""
Nexus Invoice OCR — Agente 1: Visao & OCR Multimodal
Pipeline hibrido:
  1) Google Gemini Multimodal (gemini-2.5-flash com JSON Schema estrito)
  2) Fallback Local 1: Ollama Vision (llama3.2-vision / llava)
  3) Fallback Local 2: Tesseract OCR + Parser Deterministico Regex (NF-e / NFS-e BR)
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import time
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import httpx

from .validator import ExtractedInvoice, InvoiceItem, TaxBreakdown, to_decimal

SYSTEM_OCR_PROMPT = """Voce e um auditor fiscal especialista em notas fiscais brasileiras (NF-e, NFS-e, faturas, boletos e recibos).
Extraia TODOS os campos com maxima precisao. NUNCA corrija silenciosamente o valor_total_declarado — transcreva exatamente o numero impresso no documento para que o motor matematico detecte divergencias.
Retorne APENAS um JSON valido com a estrutura:
{
  "numero_nota": "string",
  "serie": "string",
  "tipo_documento": "NF-e | NFS-e | Fatura | Recibo",
  "data_emissao": "YYYY-MM-DD",
  "data_vencimento": "YYYY-MM-DD ou null",
  "fornecedor_nome": "string",
  "fornecedor_cnpj_cpf": "00.000.000/0000-00",
  "cliente_nome": "string",
  "cliente_cnpj_cpf": "00.000.000/0000-00",
  "moeda": "BRL",
  "itens": [
    {"descricao": "string", "quantidade": 1, "valor_unitario": 100.00, "valor_total_item": 100.00}
  ],
  "impostos": {"icms": 0.00, "iss": 0.00, "pis_cofins": 0.00, "outros": 0.00, "total_impostos": 0.00},
  "desconto": 0.00,
  "frete": 0.00,
  "subtotal_itens": 100.00,
  "valor_total_declarado": 100.00,
  "confianca_ocr": 0.95,
  "field_confidences": {"fornecedor_cnpj_cpf": 0.98, "data_emissao": 0.97, "data_vencimento": 0.95, "itens": 0.96, "impostos": 0.94, "valor_total_declarado": 0.98},
  "observacoes": "string ou null"
}"""


@dataclass
class DocumentPayload:
    filename: str
    mime_type: str
    raw_bytes: bytes
    images_b64: list[str] = field(default_factory=list)
    pdf_text: str = ""


@dataclass
class ExtractionResult:
    invoice: ExtractedInvoice
    provider_used: str
    fallback_chain: list[str]
    processing_time_ms: int
    warnings: list[str] = field(default_factory=list)


def _strip_markdown_json(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def load_document(file_bytes: bytes, filename: str) -> DocumentPayload:
    """Carrega imagens (JPG/PNG/WEBP) ou PDFs com suporte a texto nativo + base64."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        mime = "application/pdf"
    elif lower.endswith(".png"):
        mime = "image/png"
    elif lower.endswith(".webp"):
        mime = "image/webp"
    else:
        mime = "image/jpeg"

    payload = DocumentPayload(filename=filename, mime_type=mime, raw_bytes=file_bytes)

    if mime == "application/pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(file_bytes))
            chunks = [page.extract_text() or "" for page in reader.pages[:5]]
            payload.pdf_text = "\n".join(chunks).strip()
        except Exception:
            payload.pdf_text = ""
    else:
        try:
            from PIL import Image, ImageOps

            img = Image.open(io.BytesIO(file_bytes))
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((2048, 2048))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=90)
            payload.images_b64.append(base64.b64encode(buf.getvalue()).decode("ascii"))
        except Exception:
            payload.images_b64.append(base64.b64encode(file_bytes).decode("ascii"))

    return payload


def _extract_gemini(payload: DocumentPayload, api_key: str) -> dict[str, Any]:
    from google import genai
    from google.genai import types

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    client = genai.Client(api_key=api_key)
    part = types.Part.from_bytes(data=payload.raw_bytes, mime_type=payload.mime_type)
    response = client.models.generate_content(
        model=model,
        contents=[part, SYSTEM_OCR_PROMPT],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )
    return json.loads(_strip_markdown_json(response.text or "{}"))


def _extract_ollama(payload: DocumentPayload) -> dict[str, Any]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("OLLAMA_VISION_MODEL", "llama3.2-vision")
    req_body: dict[str, Any] = {
        "model": model,
        "prompt": SYSTEM_OCR_PROMPT
        + (f"\n\nTexto extraido do PDF:\n{payload.pdf_text[:6000]}" if payload.pdf_text else ""),
        "format": "json",
        "stream": False,
    }
    if payload.images_b64:
        req_body["images"] = payload.images_b64[:2]

    with httpx.Client(timeout=45.0) as client:
        resp = client.post(f"{base_url}/api/generate", json=req_body)
        resp.raise_for_status()
        data = resp.json()
    return json.loads(_strip_markdown_json(data.get("response", "{}")))


def _parse_br_invoice_text(text: str, filename: str) -> dict[str, Any]:
    """Parser deterministico regex para texto extraido por Tesseract ou pypdf."""
    cnpjs = re.findall(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}", text)
    dates = re.findall(r"\b(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b", text)
    money_matches = re.findall(r"R\$\s*([\d\.]+,\d{2})", text)
    total_val = to_decimal(money_matches[-1]) if money_matches else Decimal("0.00")

    nota_match = re.search(r"(?:NF-?e?|Nota|Fatura|N[º°o]\.?)\s*[:#-]?\s*([A-Z0-9\-\/]{3,20})", text, re.I)
    numero = nota_match.group(1) if nota_match else re.sub(r"\W+", "", filename.upper())[:12] or "LOCAL-001"

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    fornecedor = lines[0][:80] if lines else f"Documento ({filename})"

    return {
        "numero_nota": numero,
        "serie": "1",
        "tipo_documento": "NF-e" if "nf" in text.lower() else "Fatura",
        "data_emissao": dates[0] if dates else time.strftime("%Y-%m-%d"),
        "data_vencimento": dates[1] if len(dates) > 1 else None,
        "fornecedor_nome": fornecedor,
        "fornecedor_cnpj_cpf": cnpjs[0] if cnpjs else "",
        "cliente_nome": "Tomador Identificado via OCR Local",
        "cliente_cnpj_cpf": cnpjs[1] if len(cnpjs) > 1 else "",
        "moeda": "BRL",
        "itens": [
            {
                "descricao": f"Item consolidado extraido de {filename}",
                "quantidade": 1,
                "valor_unitario": float(total_val),
                "valor_total_item": float(total_val),
            }
        ]
        if total_val > 0
        else [],
        "impostos": {"icms": 0.0, "iss": 0.0, "pis_cofins": 0.0, "outros": 0.0, "total_impostos": 0.0},
        "desconto": 0.0,
        "frete": 0.0,
        "subtotal_itens": float(total_val),
        "valor_total_declarado": float(total_val),
        "confianca_ocr": 0.72 if total_val > 0 and cnpjs else 0.58,
        "field_confidences": {
            "fornecedor_cnpj_cpf": 0.80 if cnpjs else 0.40,
            "valor_total_declarado": 0.78 if total_val > 0 else 0.35,
            "itens": 0.65,
        },
        "observacoes": "Extraido via fallback local (Tesseract/Regex). Recomenda-se conferencia humana.",
    }


def _extract_tesseract(payload: DocumentPayload) -> dict[str, Any]:
    text = payload.pdf_text
    if not text and payload.mime_type != "application/pdf":
        try:
            import pytesseract
            from PIL import Image

            tesseract_cmd = os.getenv("TESSERACT_CMD", "").strip()
            if tesseract_cmd:
                pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            img = Image.open(io.BytesIO(payload.raw_bytes))
            text = pytesseract.image_to_string(img, lang="por+eng")
        except Exception:
            text = ""
    return _parse_br_invoice_text(text, payload.filename)


def extract_invoice(
    file_bytes: bytes,
    filename: str,
    api_key_override: str | None = None,
    preferred_provider: str | None = None,
) -> ExtractionResult:
    """Executa cascata multimodal: Gemini -> Ollama -> Tesseract/Regex."""
    started = time.perf_counter()
    payload = load_document(file_bytes, filename)
    fallback_chain: list[str] = []
    warnings: list[str] = []
    raw_data: dict[str, Any] | None = None
    provider_used = "tesseract-regex"

    gemini_key = (api_key_override or os.getenv("GEMINI_API_KEY", "")).strip()
    order = ["gemini", "ollama", "tesseract"]
    if preferred_provider in order:
        order.remove(preferred_provider)
        order.insert(0, preferred_provider)

    for provider in order:
        fallback_chain.append(provider)
        try:
            if provider == "gemini":
                if not gemini_key:
                    warnings.append("GEMINI_API_KEY ausente; pulando para fallback local.")
                    continue
                raw_data = _extract_gemini(payload, gemini_key)
                provider_used = f"gemini ({os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')})"
                break
            if provider == "ollama":
                raw_data = _extract_ollama(payload)
                provider_used = f"ollama ({os.getenv('OLLAMA_VISION_MODEL', 'llama3.2-vision')})"
                break
            if provider == "tesseract":
                raw_data = _extract_tesseract(payload)
                provider_used = "tesseract-regex"
                break
        except Exception as exc:
            warnings.append(f"Provider '{provider}' falhou: {exc.__class__.__name__}: {str(exc)[:140]}")

    if not raw_data:
        raw_data = _parse_br_invoice_text(payload.pdf_text, filename)

    # Normaliza itens e impostos com seguranca
    raw_items = raw_data.get("itens") or []
    itens = [
        InvoiceItem(
            descricao=str(it.get("descricao") or "Item sem descricao"),
            quantidade=to_decimal(it.get("quantidade", 1), "1.00"),
            valor_unitario=to_decimal(it.get("valor_unitario", 0)),
            valor_total_item=to_decimal(it.get("valor_total_item", 0)),
        )
        for it in raw_items
        if isinstance(it, dict)
    ]
    raw_tax = raw_data.get("impostos") or {}
    impostos = TaxBreakdown(
        icms=to_decimal(raw_tax.get("icms", 0)),
        iss=to_decimal(raw_tax.get("iss", 0)),
        pis_cofins=to_decimal(raw_tax.get("pis_cofins", 0)),
        outros=to_decimal(raw_tax.get("outros", 0)),
        total_impostos=to_decimal(raw_tax.get("total_impostos", 0)),
    )

    invoice = ExtractedInvoice(
        numero_nota=str(raw_data.get("numero_nota") or "SEM-NUMERO"),
        serie=str(raw_data.get("serie") or "1"),
        tipo_documento=str(raw_data.get("tipo_documento") or "NF-e"),
        data_emissao=str(raw_data.get("data_emissao") or time.strftime("%Y-%m-%d")),
        data_vencimento=raw_data.get("data_vencimento"),
        fornecedor_nome=str(raw_data.get("fornecedor_nome") or "Fornecedor Nao Identificado"),
        fornecedor_cnpj_cpf=str(raw_data.get("fornecedor_cnpj_cpf") or ""),
        cliente_nome=str(raw_data.get("cliente_nome") or "Nexus Corp Ltda"),
        cliente_cnpj_cpf=str(raw_data.get("cliente_cnpj_cpf") or ""),
        moeda=str(raw_data.get("moeda") or "BRL"),
        itens=itens,
        impostos=impostos,
        desconto=to_decimal(raw_data.get("desconto", 0)),
        frete=to_decimal(raw_data.get("frete", 0)),
        subtotal_itens=to_decimal(raw_data.get("subtotal_itens", 0)),
        valor_total_declarado=to_decimal(raw_data.get("valor_total_declarado", 0)),
        confianca_ocr=float(raw_data.get("confianca_ocr", 0.80)),
        field_confidences=raw_data.get("field_confidences") or {},
        observacoes=raw_data.get("observacoes"),
    )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return ExtractionResult(
        invoice=invoice,
        provider_used=provider_used,
        fallback_chain=fallback_chain,
        processing_time_ms=elapsed_ms,
        warnings=warnings,
    )
