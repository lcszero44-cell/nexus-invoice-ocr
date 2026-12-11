"""
Nexus Invoice OCR — Agente 3: Fila de Revisao Humana & Persistencia SQLite
Gerencia o ciclo de vida das faturas, trilha de auditoria e sementes de demonstracao.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from .validator import AuditResult, ExtractedInvoice, InvoiceItem, TaxBreakdown, to_decimal, validate_invoice


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AuditEvent(BaseModel):
    timestamp: str
    actor: str
    action: str
    details: str


class InvoiceRecord(BaseModel):
    id: str
    filename: str
    provider_used: str = "gemini-2.5-flash"
    processing_time_ms: int = 840
    created_at: str
    updated_at: str
    status: Literal["APROVADA", "REVISAO_ALERTA", "REVISAO_CRITICA", "REJEITADA"]
    tier: Literal["VERDE", "AMARELO", "VERMELHO"]
    invoice: ExtractedInvoice
    audit: AuditResult
    audit_trail: list[AuditEvent] = Field(default_factory=list)


def build_default_samples() -> list[dict[str, Any]]:
    """4 faturas realistas (incluindo Fatura 2 com erro proposital de R$ 240,00)."""
    return [
        {
            "id": "INV-2026-001",
            "filename": "NFe_44821_CloudOps_AWS_BR.pdf",
            "provider_used": "gemini-2.5-flash",
            "processing_time_ms": 820,
            "invoice": ExtractedInvoice(
                numero_nota="NF-e 44.821",
                serie="1",
                tipo_documento="NF-e",
                data_emissao="2026-12-02",
                data_vencimento="2026-12-18",
                fornecedor_nome="CloudOps Infraestrutura & Dados Ltda",
                fornecedor_cnpj_cpf="12.345.678/0001-95",
                cliente_nome="Nexus Holdings Tecnologia S.A.",
                cliente_cnpj_cpf="11.222.333/0001-81",
                itens=[
                    InvoiceItem(
                        descricao="Cluster Kubernetes Producao (sa-east-1) - Mensal",
                        quantidade=Decimal("1.00"),
                        valor_unitario=Decimal("2850.00"),
                        valor_total_item=Decimal("2850.00"),
                    ),
                    InvoiceItem(
                        descricao="PostgreSQL Managed HA + Backups 2TB",
                        quantidade=Decimal("1.00"),
                        valor_unitario=Decimal("1240.00"),
                        valor_total_item=Decimal("1240.00"),
                    ),
                    InvoiceItem(
                        descricao="Trafego CDN & WAF Enterprise (5TB)",
                        quantidade=Decimal("2.00"),
                        valor_unitario=Decimal("185.00"),
                        valor_total_item=Decimal("370.00"),
                    ),
                ],
                impostos=TaxBreakdown(
                    icms=Decimal("0.00"),
                    iss=Decimal("223.00"),
                    pis_cofins=Decimal("167.00"),
                    outros=Decimal("0.00"),
                    total_impostos=Decimal("390.00"),
                ),
                desconto=Decimal("0.00"),
                frete=Decimal("0.00"),
                subtotal_itens=Decimal("4460.00"),
                valor_total_declarado=Decimal("4850.00"),
                confianca_ocr=0.98,
                field_confidences={
                    "fornecedor_cnpj_cpf": 0.99,
                    "data_emissao": 0.99,
                    "data_vencimento": 0.98,
                    "itens": 0.98,
                    "impostos": 0.97,
                    "valor_total_declarado": 0.99,
                },
                observacoes="Fatura recorrente de infraestrutura cloud. Pagamento via PIX/Boleto.",
            ),
        },
        {
            "id": "INV-2026-002",
            "filename": "NFe_90114_TechHardware_ERRO_SOMA.jpg",
            "provider_used": "gemini-2.5-flash",
            "processing_time_ms": 940,
            "invoice": ExtractedInvoice(
                numero_nota="NF-e 90.114",
                serie="2",
                tipo_documento="NF-e",
                data_emissao="2026-12-04",
                data_vencimento="2026-12-20",
                fornecedor_nome="Vanguard Hardware & Servidores S.A.",
                fornecedor_cnpj_cpf="23.456.789/0001-95",
                cliente_nome="Nexus Holdings Tecnologia S.A.",
                cliente_cnpj_cpf="11.222.333/0001-81",
                itens=[
                    InvoiceItem(
                        descricao="Workstation Dell Precision 3680 i9 64GB",
                        quantidade=Decimal("2.00"),
                        valor_unitario=Decimal("4500.00"),
                        valor_total_item=Decimal("9000.00"),
                    ),
                    InvoiceItem(
                        descricao="Monitor 4K IPS 27 pol USB-C Hub",
                        quantidade=Decimal("3.00"),
                        valor_unitario=Decimal("1150.00"),
                        valor_total_item=Decimal("3450.00"),
                    ),
                ],
                impostos=TaxBreakdown(
                    icms=Decimal("0.00"),
                    iss=Decimal("0.00"),
                    pis_cofins=Decimal("0.00"),
                    outros=Decimal("0.00"),
                    total_impostos=Decimal("0.00"),
                ),
                desconto=Decimal("0.00"),
                frete=Decimal("0.00"),
                subtotal_itens=Decimal("12450.00"),
                # ERRO PROPOSITAL: soma dos itens = R$ 12.450,00, mas total declarado = R$ 12.690,00 (+R$ 240,00)
                valor_total_declarado=Decimal("12690.00"),
                confianca_ocr=0.94,
                field_confidences={
                    "fornecedor_cnpj_cpf": 0.98,
                    "data_emissao": 0.97,
                    "data_vencimento": 0.96,
                    "itens": 0.95,
                    "impostos": 0.92,
                    "valor_total_declarado": 0.96,
                },
                observacoes="ATENCAO DEMO: Fatura com divergencia proposital de R$ 240,00 no total para testar o bloqueio automatico.",
            ),
        },
        {
            "id": "INV-2026-003",
            "filename": "NFSe_7721_Consultoria_Juridica_Scan.png",
            "provider_used": "ollama (llama3.2-vision)",
            "processing_time_ms": 1480,
            "invoice": ExtractedInvoice(
                numero_nota="NFS-e 7.721",
                serie="U",
                tipo_documento="NFS-e",
                data_emissao="2026-12-06",
                data_vencimento="2026-12-22",
                fornecedor_nome="Mendes & Duarte Advogados Associados",
                fornecedor_cnpj_cpf="34.567.890/0001-30",
                cliente_nome="Nexus Holdings Tecnologia S.A.",
                cliente_cnpj_cpf="11.222.333/0001-81",
                itens=[
                    InvoiceItem(
                        descricao="Assessoria Juridica Contratos SaaS & LGPD (18h)",
                        quantidade=Decimal("18.00"),
                        valor_unitario=Decimal("320.00"),
                        valor_total_item=Decimal("5760.00"),
                    ),
                    InvoiceItem(
                        descricao="Parecer Tributario ICMS/ISS Operacoes Digitais",
                        quantidade=Decimal("1.00"),
                        valor_unitario=Decimal("1140.00"),
                        valor_total_item=Decimal("1140.00"),
                    ),
                ],
                impostos=TaxBreakdown(
                    icms=Decimal("0.00"),
                    iss=Decimal("345.00"),
                    pis_cofins=Decimal("0.00"),
                    outros=Decimal("0.00"),
                    total_impostos=Decimal("345.00"),
                ),
                desconto=Decimal("0.00"),
                frete=Decimal("0.00"),
                subtotal_itens=Decimal("6900.00"),
                valor_total_declarado=Decimal("7245.00"),
                confianca_ocr=0.79,
                field_confidences={
                    "fornecedor_cnpj_cpf": 0.93,
                    "data_emissao": 0.91,
                    "data_vencimento": 0.74,
                    "itens": 0.86,
                    "impostos": 0.76,
                    "valor_total_declarado": 0.92,
                },
                observacoes="Digitalizacao com leve desfoque no campo ISS e data de vencimento.",
            ),
        },
        {
            "id": "INV-2026-004",
            "filename": "Fatura_3319_TransExpress_Logistica.pdf",
            "provider_used": "gemini-2.5-flash",
            "processing_time_ms": 760,
            "invoice": ExtractedInvoice(
                numero_nota="FAT 33.190",
                serie="1",
                tipo_documento="Fatura",
                data_emissao="2026-12-08",
                data_vencimento="2026-12-28",
                fornecedor_nome="TransExpress Logistica Corporativa Ltda",
                fornecedor_cnpj_cpf="45.678.901/0001-75",
                cliente_nome="Nexus Holdings Tecnologia S.A.",
                cliente_cnpj_cpf="11.222.333/0001-81",
                itens=[
                    InvoiceItem(
                        descricao="Frete Expresso Rodoviario SP -> Uberlandia (14 caixas)",
                        quantidade=Decimal("1.00"),
                        valor_unitario=Decimal("1420.00"),
                        valor_total_item=Decimal("1420.00"),
                    ),
                    InvoiceItem(
                        descricao="Seguro Carga Eletronica Ad Valorem (0.8%)",
                        quantidade=Decimal("1.00"),
                        valor_unitario=Decimal("340.50"),
                        valor_total_item=Decimal("340.50"),
                    ),
                ],
                impostos=TaxBreakdown(
                    icms=Decimal("210.00"),
                    iss=Decimal("0.00"),
                    pis_cofins=Decimal("0.00"),
                    outros=Decimal("0.00"),
                    total_impostos=Decimal("210.00"),
                ),
                desconto=Decimal("80.00"),
                frete=Decimal("0.00"),
                subtotal_itens=Decimal("1760.50"),
                valor_total_declarado=Decimal("1890.50"),
                confianca_ocr=0.96,
                field_confidences={
                    "fornecedor_cnpj_cpf": 0.98,
                    "data_emissao": 0.97,
                    "data_vencimento": 0.96,
                    "itens": 0.96,
                    "impostos": 0.95,
                    "valor_total_declarado": 0.98,
                },
                observacoes="Desconto fidelidade corporativa de R$ 80,00 aplicado corretamente.",
            ),
        },
    ]


class ReviewQueueRepository:
    """Repositorio SQLite (ou :memory: para testes) da fila de revisao humana."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or os.getenv("DB_PATH", "backend/nexus_ocr.db")
        if self.db_path != ":memory:":
            parent = os.path.dirname(self.db_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._init_schema()
        if self.count() == 0:
            self.seed_samples()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                tier TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM invoices").fetchone()
        return int(row[0]) if row else 0

    def seed_samples(self) -> list[InvoiceRecord]:
        created: list[InvoiceRecord] = []
        for sample in build_default_samples():
            rec = self.add_invoice(
                invoice=sample["invoice"],
                filename=sample["filename"],
                provider_used=sample["provider_used"],
                processing_time_ms=sample["processing_time_ms"],
                custom_id=sample["id"],
            )
            created.append(rec)
        return created

    def reset_samples(self) -> list[InvoiceRecord]:
        self._conn.execute("DELETE FROM invoices")
        self._conn.commit()
        return self.seed_samples()

    def _save(self, record: InvoiceRecord) -> InvoiceRecord:
        self._conn.execute(
            """
            INSERT INTO invoices (id, status, tier, created_at, updated_at, payload_json)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                tier = excluded.tier,
                updated_at = excluded.updated_at,
                payload_json = excluded.payload_json
            """,
            (
                record.id,
                record.status,
                record.tier,
                record.created_at,
                record.updated_at,
                record.model_dump_json(),
            ),
        )
        self._conn.commit()
        return record

    def add_invoice(
        self,
        invoice: ExtractedInvoice,
        filename: str,
        provider_used: str = "gemini-2.5-flash",
        processing_time_ms: int = 0,
        custom_id: str | None = None,
    ) -> InvoiceRecord:
        now = utc_now_iso()
        audit = validate_invoice(invoice)
        rec = InvoiceRecord(
            id=custom_id or f"INV-{uuid.uuid4().hex[:8].upper()}",
            filename=filename,
            provider_used=provider_used,
            processing_time_ms=processing_time_ms,
            created_at=now,
            updated_at=now,
            status=audit.status,
            tier=audit.tier,
            invoice=invoice,
            audit=audit,
            audit_trail=[
                AuditEvent(
                    timestamp=now,
                    actor=f"OCR ({provider_used})",
                    action="EXTRACTED_AND_AUDITED",
                    details=audit.resumo,
                )
            ],
        )
        return self._save(rec)

    def list_invoices(self, status: str | None = None, tier: str | None = None) -> list[InvoiceRecord]:
        query = "SELECT payload_json FROM invoices WHERE 1=1"
        params: list[Any] = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if tier:
            query += " AND tier = ?"
            params.append(tier)
        query += " ORDER BY created_at DESC, id ASC"
        rows = self._conn.execute(query, params).fetchall()
        return [InvoiceRecord.model_validate_json(r[0]) for r in rows]

    def get(self, record_id: str) -> InvoiceRecord | None:
        row = self._conn.execute("SELECT payload_json FROM invoices WHERE id = ?", (record_id,)).fetchone()
        return InvoiceRecord.model_validate_json(row[0]) if row else None

    def patch_and_reaudit(self, record_id: str, patch: dict[str, Any], actor: str = "Analista Financeiro") -> InvoiceRecord | None:
        rec = self.get(record_id)
        if not rec:
            return None
        inv_dict = rec.invoice.model_dump()
        for field_name in (
            "fornecedor_cnpj_cpf",
            "data_emissao",
            "data_vencimento",
            "subtotal_itens",
            "valor_total_declarado",
            "desconto",
            "frete",
            "confianca_ocr",
            "observacoes",
        ):
            if field_name in patch and patch[field_name] is not None:
                inv_dict[field_name] = patch[field_name]
        if "itens" in patch and patch["itens"] is not None:
            inv_dict["itens"] = patch["itens"]
        if "impostos" in patch and patch["impostos"] is not None:
            inv_dict["impostos"] = patch["impostos"]
        # Se o humano revisou campos de baixa confianca, eleva confianca revisada
        if patch.get("human_verified_fields"):
            inv_dict["confianca_ocr"] = max(float(inv_dict.get("confianca_ocr", 0.9)), 0.95)
            inv_dict["field_confidences"] = {
                k: max(float(v), 0.95) for k, v in (inv_dict.get("field_confidences") or {}).items()
            }

        updated_invoice = ExtractedInvoice.model_validate(inv_dict)
        audit = validate_invoice(updated_invoice)
        now = utc_now_iso()
        rec.invoice = updated_invoice
        rec.audit = audit
        rec.status = audit.status
        rec.tier = audit.tier
        rec.updated_at = now
        rec.audit_trail.append(
            AuditEvent(
                timestamp=now,
                actor=actor,
                action="EDITED_AND_REAUDITED",
                details=f"Campos atualizados e re-auditados -> {audit.status} ({audit.resumo})",
            )
        )
        return self._save(rec)

    def approve(self, record_id: str, actor: str = "Analista Financeiro", reason: str = "Validado manualmente") -> InvoiceRecord | None:
        rec = self.get(record_id)
        if not rec:
            return None
        now = utc_now_iso()
        rec.status = "APROVADA"
        rec.tier = "VERDE"
        rec.updated_at = now
        rec.audit_trail.append(
            AuditEvent(
                timestamp=now,
                actor=actor,
                action="MANUAL_APPROVE",
                details=reason,
            )
        )
        return self._save(rec)

    def reject(self, record_id: str, actor: str = "Analista Financeiro", reason: str = "Rejeitada na auditoria") -> InvoiceRecord | None:
        rec = self.get(record_id)
        if not rec:
            return None
        now = utc_now_iso()
        rec.status = "REJEITADA"
        rec.tier = "VERMELHO"
        rec.updated_at = now
        rec.audit_trail.append(
            AuditEvent(
                timestamp=now,
                actor=actor,
                action="MANUAL_REJECT",
                details=reason,
            )
        )
        return self._save(rec)

    def get_summary(self) -> dict[str, Any]:
        records = self.list_invoices()
        total_value = sum((r.invoice.valor_total_declarado for r in records), Decimal("0.00"))
        approved_value = sum(
            (r.invoice.valor_total_declarado for r in records if r.status == "APROVADA"), Decimal("0.00")
        )
        return {
            "total": len(records),
            "aprovadas": sum(1 for r in records if r.status == "APROVADA"),
            "revisao_alerta": sum(1 for r in records if r.status == "REVISAO_ALERTA"),
            "revisao_critica": sum(1 for r in records if r.status == "REVISAO_CRITICA"),
            "rejeitadas": sum(1 for r in records if r.status == "REJEITADA"),
            "valor_total": str(total_value),
            "valor_aprovado": str(approved_value),
        }
