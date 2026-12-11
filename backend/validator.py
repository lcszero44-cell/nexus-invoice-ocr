"""
Nexus Invoice OCR — Agente 2: Validacao Financeira & Auditoria Matematica
Schemas Pydantic v2 rigorosos + validacao Decimal (centavos) + CNPJ/CPF Mod-11.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

CENT = Decimal("0.01")


def to_decimal(value: Any, default: str = "0.00") -> Decimal:
    if value is None or value == "":
        return Decimal(default)
    if isinstance(value, Decimal):
        return value.quantize(CENT, rounding=ROUND_HALF_UP)
    if isinstance(value, (int, float)):
        return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    raw = str(value).strip().replace("R$", "").replace(" ", "")
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(",", ".")
    try:
        return Decimal(raw).quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return Decimal(default)


def clean_digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def validate_cpf(cpf: str) -> bool:
    digits = clean_digits(cpf)
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    for check_pos in (9, 10):
        total = sum(int(digits[i]) * (check_pos + 1 - i) for i in range(check_pos))
        rem = (total * 10) % 11
        expected = 0 if rem == 10 else rem
        if int(digits[check_pos]) != expected:
            return False
    return True


def validate_cnpj(cnpj: str) -> bool:
    digits = clean_digits(cnpj)
    if len(digits) != 14 or len(set(digits)) == 1:
        return False
    weights_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    weights_2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    def calc(nums: str, weights: list[int]) -> int:
        s = sum(int(n) * w for n, w in zip(nums, weights))
        rem = s % 11
        return 0 if rem < 2 else 11 - rem

    d1 = calc(digits[:12], weights_1)
    d2 = calc(digits[:12] + str(d1), weights_2)
    return digits[-2:] == f"{d1}{d2}"


def validate_cnpj_cpf(doc: str | None) -> tuple[bool, str]:
    digits = clean_digits(doc)
    if len(digits) == 11:
        return validate_cpf(digits), "CPF"
    if len(digits) == 14:
        return validate_cnpj(digits), "CNPJ"
    return False, "DESCONHECIDO"


def parse_flexible_date(val: Any) -> date | None:
    if val is None or val == "":
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        return val.date()
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


class InvoiceItem(BaseModel):
    descricao: str = Field(..., min_length=1)
    quantidade: Decimal = Field(..., gt=Decimal("0"))
    valor_unitario: Decimal = Field(..., ge=Decimal("0"))
    valor_total_item: Decimal = Field(..., ge=Decimal("0"))

    @field_validator("quantidade", "valor_unitario", "valor_total_item", mode="before")
    @classmethod
    def _coerce_dec(cls, v: Any) -> Decimal:
        return to_decimal(v)


class TaxBreakdown(BaseModel):
    icms: Decimal = Decimal("0.00")
    iss: Decimal = Decimal("0.00")
    pis_cofins: Decimal = Decimal("0.00")
    outros: Decimal = Decimal("0.00")
    total_impostos: Decimal = Decimal("0.00")

    @field_validator("icms", "iss", "pis_cofins", "outros", "total_impostos", mode="before")
    @classmethod
    def _coerce_dec(cls, v: Any) -> Decimal:
        return to_decimal(v)


class ExtractedInvoice(BaseModel):
    numero_nota: str = Field(..., min_length=1)
    serie: str | None = "1"
    tipo_documento: str = "NF-e"
    data_emissao: str
    data_vencimento: str | None = None
    fornecedor_nome: str = Field(..., min_length=1)
    fornecedor_cnpj_cpf: str
    cliente_nome: str = "Empresa Cliente Ltda"
    cliente_cnpj_cpf: str = ""
    moeda: str = "BRL"
    itens: list[InvoiceItem] = Field(default_factory=list)
    impostos: TaxBreakdown = Field(default_factory=TaxBreakdown)
    desconto: Decimal = Decimal("0.00")
    frete: Decimal = Decimal("0.00")
    subtotal_itens: Decimal = Decimal("0.00")
    valor_total_declarado: Decimal = Decimal("0.00")
    confianca_ocr: float = Field(default=0.95, ge=0.0, le=1.0)
    field_confidences: dict[str, float] = Field(default_factory=dict)
    observacoes: str | None = None

    @field_validator("desconto", "frete", "subtotal_itens", "valor_total_declarado", mode="before")
    @classmethod
    def _coerce_dec(cls, v: Any) -> Decimal:
        return to_decimal(v)


class AuditFinding(BaseModel):
    codigo: str
    severidade: Literal["error", "warning", "info"]
    campo: str
    mensagem: str
    esperado: str | None = None
    encontrado: str | None = None
    diferenca: Decimal | None = None


class AuditResult(BaseModel):
    status: Literal["APROVADA", "REVISAO_ALERTA", "REVISAO_CRITICA"]
    tier: Literal["VERDE", "AMARELO", "VERMELHO"]
    soma_itens_calculada: Decimal
    total_calculado: Decimal
    valor_total_declarado: Decimal
    diferenca_total: Decimal
    fornecedor_doc_valido: bool
    cliente_doc_valido: bool
    findings: list[AuditFinding] = Field(default_factory=list)
    resumo: str


def fmt_brl(val: Decimal) -> str:
    sign = "-" if val < 0 else ""
    abs_val = abs(val).quantize(CENT, rounding=ROUND_HALF_UP)
    s = f"{abs_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sign}R$ {s}"


def validate_invoice(
    inv: ExtractedInvoice,
    min_auto_approve_confidence: float = 0.88,
    alert_confidence_threshold: float = 0.70,
) -> AuditResult:
    """Executa auditoria matematica e cadastral deterministica com precisao de centavos."""
    findings: list[AuditFinding] = []

    # 1. Validar cada item (quantidade * valor_unitario == valor_total_item)
    soma_itens = Decimal("0.00")
    for idx, item in enumerate(inv.itens):
        esperado_item = (item.quantidade * item.valor_unitario).quantize(CENT, rounding=ROUND_HALF_UP)
        soma_itens += item.valor_total_item
        if esperado_item != item.valor_total_item:
            diff_item = (item.valor_total_item - esperado_item).quantize(CENT, rounding=ROUND_HALF_UP)
            findings.append(
                AuditFinding(
                    codigo="ITEM_TOTAL_MISMATCH",
                    severidade="error",
                    campo=f"itens[{idx}].valor_total_item",
                    mensagem=(
                        f"Item #{idx + 1} ({item.descricao}): {item.quantidade} x "
                        f"{fmt_brl(item.valor_unitario)} = {fmt_brl(esperado_item)}, "
                        f"mas a nota declara {fmt_brl(item.valor_total_item)}."
                    ),
                    esperado=str(esperado_item),
                    encontrado=str(item.valor_total_item),
                    diferenca=diff_item,
                )
            )

    if len(inv.itens) == 0:
        findings.append(
            AuditFinding(
                codigo="EMPTY_ITEMS",
                severidade="warning",
                campo="itens",
                mensagem="Nenhum item discriminado foi extraido pelo OCR.",
            )
        )

    # 2. Validar soma de impostos
    soma_impostos = (
        inv.impostos.icms + inv.impostos.iss + inv.impostos.pis_cofins + inv.impostos.outros
    ).quantize(CENT, rounding=ROUND_HALF_UP)
    if soma_impostos != inv.impostos.total_impostos:
        diff_tax = (inv.impostos.total_impostos - soma_impostos).quantize(CENT, rounding=ROUND_HALF_UP)
        findings.append(
            AuditFinding(
                codigo="TAX_SUM_MISMATCH",
                severidade="error",
                campo="impostos.total_impostos",
                mensagem=(
                    f"Soma dos tributos ({fmt_brl(soma_impostos)}) diverge do "
                    f"total de impostos declarado ({fmt_brl(inv.impostos.total_impostos)})."
                ),
                esperado=str(soma_impostos),
                encontrado=str(inv.impostos.total_impostos),
                diferenca=diff_tax,
            )
        )

    # 3. Validar subtotal dos itens
    if len(inv.itens) > 0 and soma_itens != inv.subtotal_itens:
        diff_sub = (inv.subtotal_itens - soma_itens).quantize(CENT, rounding=ROUND_HALF_UP)
        findings.append(
            AuditFinding(
                codigo="SUBTOTAL_MISMATCH",
                severidade="error",
                campo="subtotal_itens",
                mensagem=(
                    f"Soma dos itens ({fmt_brl(soma_itens)}) diverge do subtotal "
                    f"declarado ({fmt_brl(inv.subtotal_itens)})."
                ),
                esperado=str(soma_itens),
                encontrado=str(inv.subtotal_itens),
                diferenca=diff_sub,
            )
        )

    # 4. Validar valor total final
    base_subtotal = soma_itens if len(inv.itens) > 0 else inv.subtotal_itens
    total_calculado = (
        base_subtotal + inv.impostos.total_impostos + inv.frete - inv.desconto
    ).quantize(CENT, rounding=ROUND_HALF_UP)
    diferenca_total = (inv.valor_total_declarado - total_calculado).quantize(CENT, rounding=ROUND_HALF_UP)

    if diferenca_total != Decimal("0.00"):
        findings.append(
            AuditFinding(
                codigo="GRAND_TOTAL_MISMATCH",
                severidade="error",
                campo="valor_total_declarado",
                mensagem=(
                    f"Divergencia matematica no total da nota: calculado {fmt_brl(total_calculado)} "
                    f"vs declarado {fmt_brl(inv.valor_total_declarado)} (diferenca de {fmt_brl(diferenca_total)})."
                ),
                esperado=str(total_calculado),
                encontrado=str(inv.valor_total_declarado),
                diferenca=diferenca_total,
            )
        )

    if inv.valor_total_declarado <= Decimal("0.00"):
        findings.append(
            AuditFinding(
                codigo="NON_POSITIVE_TOTAL",
                severidade="error",
                campo="valor_total_declarado",
                mensagem="Valor total da fatura deve ser maior que zero.",
            )
        )

    # 5. Validar CNPJ/CPF do fornecedor e cliente
    forn_ok, forn_tipo = validate_cnpj_cpf(inv.fornecedor_cnpj_cpf)
    if not forn_ok:
        findings.append(
            AuditFinding(
                codigo="INVALID_SUPPLIER_DOC",
                severidade="error",
                campo="fornecedor_cnpj_cpf",
                mensagem=f"CNPJ/CPF do fornecedor invalido ({inv.fornecedor_cnpj_cpf or 'ausente'}).",
                encontrado=inv.fornecedor_cnpj_cpf,
            )
        )

    cli_ok = True
    if clean_digits(inv.cliente_cnpj_cpf):
        cli_ok, _ = validate_cnpj_cpf(inv.cliente_cnpj_cpf)
        if not cli_ok:
            findings.append(
                AuditFinding(
                    codigo="INVALID_CLIENT_DOC",
                    severidade="warning",
                    campo="cliente_cnpj_cpf",
                    mensagem=f"CNPJ/CPF do tomador/cliente invalido ({inv.cliente_cnpj_cpf}).",
                    encontrado=inv.cliente_cnpj_cpf,
                )
            )

    # 6. Validar datas
    dt_emissao = parse_flexible_date(inv.data_emissao)
    if dt_emissao is None:
        findings.append(
            AuditFinding(
                codigo="INVALID_ISSUE_DATE",
                severidade="error",
                campo="data_emissao",
                mensagem=f"Data de emissao ilegivel ou invalida: '{inv.data_emissao}'.",
                encontrado=inv.data_emissao,
            )
        )

    if inv.data_vencimento:
        dt_venc = parse_flexible_date(inv.data_vencimento)
        if dt_venc is None:
            findings.append(
                AuditFinding(
                    codigo="INVALID_DUE_DATE",
                    severidade="warning",
                    campo="data_vencimento",
                    mensagem=f"Data de vencimento ilegivel ou borrada: '{inv.data_vencimento}'.",
                    encontrado=inv.data_vencimento,
                )
            )
        elif dt_emissao is not None and dt_venc < dt_emissao:
            findings.append(
                AuditFinding(
                    codigo="DUE_BEFORE_ISSUE",
                    severidade="error",
                    campo="data_vencimento",
                    mensagem=(
                        f"Data de vencimento ({dt_venc.isoformat()}) anterior a "
                        f"emissao ({dt_emissao.isoformat()})."
                    ),
                )
            )
    else:
        findings.append(
            AuditFinding(
                codigo="MISSING_DUE_DATE",
                severidade="info",
                campo="data_vencimento",
                mensagem="Data de vencimento nao informada no documento.",
            )
        )

    # 7. Validar confianca OCR geral e por campo
    if inv.confianca_ocr < alert_confidence_threshold:
        findings.append(
            AuditFinding(
                codigo="CRITICAL_LOW_CONFIDENCE",
                severidade="error",
                campo="confianca_ocr",
                mensagem=f"Confianca OCR critica ({inv.confianca_ocr * 100:.0f}% < {alert_confidence_threshold * 100:.0f}%).",
            )
        )
    elif inv.confianca_ocr < min_auto_approve_confidence:
        findings.append(
            AuditFinding(
                codigo="LOW_OCR_CONFIDENCE",
                severidade="warning",
                campo="confianca_ocr",
                mensagem=(
                    f"Confianca OCR abaixo do limiar de aprovacao automatica "
                    f"({inv.confianca_ocr * 100:.0f}% < {min_auto_approve_confidence * 100:.0f}%)."
                ),
            )
        )

    for field_name, score in (inv.field_confidences or {}).items():
        if score < 0.82:
            findings.append(
                AuditFinding(
                    codigo="LOW_FIELD_CONFIDENCE",
                    severidade="warning",
                    campo=field_name,
                    mensagem=f"Campo '{field_name}' com baixa legibilidade no OCR ({score * 100:.0f}%).",
                )
            )

    # 8. Classificacao final do semaforo
    has_error = any(f.severidade == "error" for f in findings)
    has_warning = any(f.severidade == "warning" for f in findings)

    if has_error:
        status: Literal["APROVADA", "REVISAO_ALERTA", "REVISAO_CRITICA"] = "REVISAO_CRITICA"
        tier: Literal["VERDE", "AMARELO", "VERMELHO"] = "VERMELHO"
        err_count = sum(1 for f in findings if f.severidade == "error")
        resumo = f"Bloqueada automaticamente: {err_count} divergencia(s) critica(s) detectada(s)."
    elif has_warning:
        status = "REVISAO_ALERTA"
        tier = "AMARELO"
        warn_count = sum(1 for f in findings if f.severidade == "warning")
        resumo = f"Encaminhada para revisao humana: {warn_count} alerta(s) de confianca/legibilidade."
    else:
        status = "APROVADA"
        tier = "VERDE"
        resumo = "Aprovada automaticamente: 100% de integridade matematica e cadastral."

    return AuditResult(
        status=status,
        tier=tier,
        soma_itens_calculada=soma_itens,
        total_calculado=total_calculado,
        valor_total_declarado=inv.valor_total_declarado,
        diferenca_total=diferenca_total,
        fornecedor_doc_valido=forn_ok,
        cliente_doc_valido=cli_ok,
        findings=findings,
        resumo=resumo,
    )
