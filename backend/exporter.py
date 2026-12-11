"""
Nexus Invoice OCR — Agente 3: Exportador 1-Clique (JSON, CSV PT-BR Excel e XLSX)
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from typing import Literal

from .review_queue import InvoiceRecord


def _fmt_ptbr_num(val) -> str:
    return f"{float(val):.2f}".replace(".", ",")


def export_batch(
    records: list[InvoiceRecord],
    fmt: Literal["json", "csv", "xlsx"] = "csv",
) -> tuple[bytes, str, str]:
    stamp = datetime.now().strftime("%Y%m%d_%H%M")

    if fmt == "json":
        payload = {
            "exported_at": datetime.now().isoformat(),
            "total_records": len(records),
            "invoices": [json.loads(r.model_dump_json()) for r in records],
        }
        return (
            json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"),
            "application/json; charset=utf-8",
            f"nexus_faturas_{stamp}.json",
        )

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
        writer.writerow(
            [
                "ID",
                "Status",
                "Semaforo",
                "Numero Nota",
                "Tipo",
                "Emissao",
                "Vencimento",
                "Fornecedor",
                "CNPJ/CPF Fornecedor",
                "Subtotal Itens",
                "Impostos",
                "Frete",
                "Desconto",
                "Total Calculado",
                "Total Declarado",
                "Diferenca",
                "Confianca OCR (%)",
                "Provider",
            ]
        )
        for r in records:
            inv = r.invoice
            writer.writerow(
                [
                    r.id,
                    r.status,
                    r.tier,
                    inv.numero_nota,
                    inv.tipo_documento,
                    inv.data_emissao,
                    inv.data_vencimento or "",
                    inv.fornecedor_nome,
                    inv.fornecedor_cnpj_cpf,
                    _fmt_ptbr_num(r.audit.soma_itens_calculada),
                    _fmt_ptbr_num(inv.impostos.total_impostos),
                    _fmt_ptbr_num(inv.frete),
                    _fmt_ptbr_num(inv.desconto),
                    _fmt_ptbr_num(r.audit.total_calculado),
                    _fmt_ptbr_num(inv.valor_total_declarado),
                    _fmt_ptbr_num(r.audit.diferenca_total),
                    f"{inv.confianca_ocr * 100:.0f}%",
                    r.provider_used,
                ]
            )
        return (
            buf.getvalue().encode("utf-8-sig"),
            "text/csv; charset=utf-8",
            f"nexus_faturas_{stamp}.csv",
        )

    # XLSX via openpyxl (com fallback limpo para SpreadsheetML XML se indisponivel)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        wb = Workbook()
        ws = wb.active
        ws.title = "Faturas"
        headers = [
            "ID",
            "Status",
            "Numero Nota",
            "Emissao",
            "Vencimento",
            "Fornecedor",
            "CNPJ/CPF",
            "Subtotal",
            "Impostos",
            "Desconto",
            "Total Calculado",
            "Total Declarado",
            "Diferenca",
            "Confianca OCR",
        ]
        ws.append(headers)
        header_fill = PatternFill(start_color="0B111E", end_color="0B111E", fill_type="solid")
        header_font = Font(color="F8FAFC", bold=True)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font

        for r in records:
            inv = r.invoice
            ws.append(
                [
                    r.id,
                    r.status,
                    inv.numero_nota,
                    inv.data_emissao,
                    inv.data_vencimento or "",
                    inv.fornecedor_nome,
                    inv.fornecedor_cnpj_cpf,
                    float(r.audit.soma_itens_calculada),
                    float(inv.impostos.total_impostos),
                    float(inv.desconto),
                    float(r.audit.total_calculado),
                    float(inv.valor_total_declarado),
                    float(r.audit.diferenca_total),
                    round(inv.confianca_ocr * 100, 1),
                ]
            )

        ws_items = wb.create_sheet("Itens")
        ws_items.append(["ID Fatura", "Numero Nota", "Descricao", "Quantidade", "Valor Unitario", "Total Item"])
        for cell in ws_items[1]:
            cell.fill = header_fill
            cell.font = header_font
        for r in records:
            for it in r.invoice.itens:
                ws_items.append(
                    [
                        r.id,
                        r.invoice.numero_nota,
                        it.descricao,
                        float(it.quantidade),
                        float(it.valor_unitario),
                        float(it.valor_total_item),
                    ]
                )

        out = io.BytesIO()
        wb.save(out)
        return (
            out.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"nexus_faturas_{stamp}.xlsx",
        )
    except Exception:
        # Fallback CSV se openpyxl nao estiver instalado
        return export_batch(records, fmt="csv")
