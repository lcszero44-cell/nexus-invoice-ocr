"""Testes automatizados do motor de auditoria matematica, fila de revisao e exportacao."""

from decimal import Decimal

from backend.exporter import export_batch
from backend.review_queue import ReviewQueueRepository
from backend.validator import (
    ExtractedInvoice,
    InvoiceItem,
    TaxBreakdown,
    validate_cnpj,
    validate_cpf,
    validate_invoice,
)


def test_cnpj_cpf_mod11():
    assert validate_cnpj("11.222.333/0001-81") is True
    assert validate_cnpj("12.345.678/0001-95") is True
    assert validate_cnpj("11.222.333/0001-99") is False
    assert validate_cnpj("00.000.000/0000-00") is False
    assert validate_cpf("111.111.111-11") is False


def test_sample_invoices_classification():
    repo = ReviewQueueRepository(db_path=":memory:")
    summary = repo.get_summary()
    assert summary["total"] == 4
    assert summary["aprovadas"] == 2
    assert summary["revisao_alerta"] == 1
    assert summary["revisao_critica"] == 1

    # Fatura 2 deve estar bloqueada por divergencia matematica de R$ 240,00
    inv2 = repo.get("INV-2026-002")
    assert inv2 is not None
    assert inv2.status == "REVISAO_CRITICA"
    assert inv2.tier == "VERMELHO"
    assert inv2.audit.diferenca_total == Decimal("240.00")

    # Corrigindo o total declarado para 12450.00 deve aprovar automaticamente!
    fixed = repo.patch_and_reaudit("INV-2026-002", {"valor_total_declarado": "12450.00"})
    assert fixed is not None
    assert fixed.status == "APROVADA"
    assert fixed.tier == "VERDE"
    assert fixed.audit.diferenca_total == Decimal("0.00")


def test_penny_divergence_blocks_invoice():
    inv = ExtractedInvoice(
        numero_nota="NF-999",
        data_emissao="2026-12-10",
        fornecedor_nome="Fornecedor Teste Ltda",
        fornecedor_cnpj_cpf="12.345.678/0001-95",
        itens=[
            InvoiceItem(
                descricao="Licenca Software",
                quantidade=Decimal("1"),
                valor_unitario=Decimal("100.00"),
                valor_total_item=Decimal("100.00"),
            )
        ],
        impostos=TaxBreakdown(total_impostos=Decimal("0.00")),
        subtotal_itens=Decimal("100.00"),
        valor_total_declarado=Decimal("100.01"),  # 1 centavo de divergencia
        confianca_ocr=0.99,
    )
    audit = validate_invoice(inv)
    assert audit.status == "REVISAO_CRITICA"
    assert audit.diferenca_total == Decimal("0.01")


def test_exporters():
    repo = ReviewQueueRepository(db_path=":memory:")
    approved = repo.list_invoices(status="APROVADA")
    for fmt in ("json", "csv", "xlsx"):
        content, mime, filename = export_batch(approved, fmt=fmt)
        assert len(content) > 50
        assert filename.startswith("nexus_faturas_")
