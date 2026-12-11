// Motor de Auditoria Matematica & CNPJ/CPF Mod-11 (Client-Side Mirror do Python)

export function round2(n) {
  return Math.round((Number(n || 0) + Number.EPSILON) * 100) / 100;
}

export function fmtBRL(n) {
  const num = Number(n || 0);
  const sign = num < 0 ? "-" : "";
  return `${sign}R$ ${Math.abs(num).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function cleanDigits(str) {
  return String(str || "").replace(/\D/g, "");
}

export function validateCPF(cpf) {
  const d = cleanDigits(cpf);
  if (d.length !== 11 || /^(\d)\1+$/.test(d)) return false;
  for (const pos of [9, 10]) {
    let sum = 0;
    for (let i = 0; i < pos; i++) sum += Number(d[i]) * (pos + 1 - i);
    const rem = (sum * 10) % 11;
    const exp = rem === 10 ? 0 : rem;
    if (Number(d[pos]) !== exp) return false;
  }
  return true;
}

export function validateCNPJ(cnpj) {
  const d = cleanDigits(cnpj);
  if (d.length !== 14 || /^(\d)\1+$/.test(d)) return false;
  const w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const calc = (slice, weights) => {
    const s = slice.split("").reduce((acc, ch, i) => acc + Number(ch) * weights[i], 0);
    const r = s % 11;
    return r < 2 ? 0 : 11 - r;
  };
  const d1 = calc(d.slice(0, 12), w1);
  const d2 = calc(d.slice(0, 12) + d1, w2);
  return d.slice(12) === `${d1}${d2}`;
}

export function validateCnpjCpf(doc) {
  const d = cleanDigits(doc);
  if (d.length === 11) return validateCPF(d);
  if (d.length === 14) return validateCNPJ(d);
  return false;
}

export function auditInvoice(inv) {
  const findings = [];
  let somaItens = 0;

  (inv.itens || []).forEach((item, idx) => {
    const esperado = round2(Number(item.quantidade) * Number(item.valor_unitario));
    const declarado = round2(item.valor_total_item);
    somaItens = round2(somaItens + declarado);
    if (esperado !== declarado) {
      findings.push({
        codigo: "ITEM_TOTAL_MISMATCH",
        severidade: "error",
        campo: `itens[${idx}].valor_total_item`,
        mensagem: `Item #${idx + 1} (${item.descricao}): ${item.quantidade} × ${fmtBRL(item.valor_unitario)} = ${fmtBRL(esperado)}, mas a nota declara ${fmtBRL(declarado)}.`,
        diferenca: round2(declarado - esperado)
      });
    }
  });

  if (!inv.itens || inv.itens.length === 0) {
    findings.push({
      codigo: "EMPTY_ITEMS",
      severidade: "warning",
      campo: "itens",
      mensagem: "Nenhum item discriminado foi extraido pelo OCR."
    });
  }

  const imp = inv.impostos || { icms: 0, iss: 0, pis_cofins: 0, outros: 0, total_impostos: 0 };
  const somaImpostos = round2(Number(imp.icms || 0) + Number(imp.iss || 0) + Number(imp.pis_cofins || 0) + Number(imp.outros || 0));
  const totalImpostos = round2(imp.total_impostos || 0);
  if (somaImpostos !== totalImpostos) {
    findings.push({
      codigo: "TAX_SUM_MISMATCH",
      severidade: "error",
      campo: "impostos.total_impostos",
      mensagem: `Soma dos tributos (${fmtBRL(somaImpostos)}) diverge do total de impostos declarado (${fmtBRL(totalImpostos)}).`,
      diferenca: round2(totalImpostos - somaImpostos)
    });
  }

  const subtotalDecl = round2(inv.subtotal_itens || 0);
  if (inv.itens && inv.itens.length > 0 && somaItens !== subtotalDecl) {
    findings.push({
      codigo: "SUBTOTAL_MISMATCH",
      severidade: "error",
      campo: "subtotal_itens",
      mensagem: `Soma dos itens (${fmtBRL(somaItens)}) diverge do subtotal declarado (${fmtBRL(subtotalDecl)}).`,
      diferenca: round2(subtotalDecl - somaItens)
    });
  }

  const baseSub = inv.itens && inv.itens.length > 0 ? somaItens : subtotalDecl;
  const totalCalculado = round2(baseSub + totalImpostos + Number(inv.frete || 0) - Number(inv.desconto || 0));
  const totalDeclarado = round2(inv.valor_total_declarado || 0);
  const diferencaTotal = round2(totalDeclarado - totalCalculado);

  if (diferencaTotal !== 0) {
    findings.push({
      codigo: "GRAND_TOTAL_MISMATCH",
      severidade: "error",
      campo: "valor_total_declarado",
      mensagem: `Divergencia matematica no total da nota: calculado ${fmtBRL(totalCalculado)} vs declarado ${fmtBRL(totalDeclarado)} (diferenca de ${fmtBRL(diferencaTotal)}).`,
      diferenca: diferencaTotal
    });
  }

  const fornOk = validateCnpjCpf(inv.fornecedor_cnpj_cpf);
  if (!fornOk) {
    findings.push({
      codigo: "INVALID_SUPPLIER_DOC",
      severidade: "error",
      campo: "fornecedor_cnpj_cpf",
      mensagem: `CNPJ/CPF do fornecedor invalido (${inv.fornecedor_cnpj_cpf || "ausente"}).`
    });
  }

  const conf = Number(inv.confianca_ocr ?? 0.95);
  if (conf < 0.70) {
    findings.push({
      codigo: "CRITICAL_LOW_CONFIDENCE",
      severidade: "error",
      campo: "confianca_ocr",
      mensagem: `Confianca OCR critica (${Math.round(conf * 100)}% < 70%).`
    });
  } else if (conf < 0.88) {
    findings.push({
      codigo: "LOW_OCR_CONFIDENCE",
      severidade: "warning",
      campo: "confianca_ocr",
      mensagem: `Confianca OCR abaixo do limiar de aprovacao automatica (${Math.round(conf * 100)}% < 88%).`
    });
  }

  Object.entries(inv.field_confidences || {}).forEach(([field, score]) => {
    if (Number(score) < 0.82) {
      findings.push({
        codigo: "LOW_FIELD_CONFIDENCE",
        severidade: "warning",
        campo: field,
        mensagem: `Campo '${field}' com baixa legibilidade no OCR (${Math.round(score * 100)}%).`
      });
    }
  });

  const hasError = findings.some((f) => f.severidade === "error");
  const hasWarn = findings.some((f) => f.severidade === "warning");

  let status = "APROVADA";
  let tier = "VERDE";
  let resumo = "Aprovada automaticamente: 100% de integridade matematica e cadastral.";

  if (hasError) {
    status = "REVISAO_CRITICA";
    tier = "VERMELHO";
    const n = findings.filter((f) => f.severidade === "error").length;
    resumo = `Bloqueada automaticamente: ${n} divergencia(s) critica(s) detectada(s).`;
  } else if (hasWarn) {
    status = "REVISAO_ALERTA";
    tier = "AMARELO";
    const n = findings.filter((f) => f.severidade === "warning").length;
    resumo = `Encaminhada para revisao humana: ${n} alerta(s) de confianca/legibilidade.`;
  }

  return {
    status,
    tier,
    soma_itens_calculada: somaItens,
    total_calculado: totalCalculado,
    valor_total_declarado: totalDeclarado,
    diferenca_total: diferencaTotal,
    fornecedor_doc_valido: fornOk,
    findings,
    resumo
  };
}
