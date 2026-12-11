// Renderizador SVG realista de DANFE / NFS-e com bounding boxes OCR clicaveis
import { fmtBRL } from "./auditor-engine.js";

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function renderInvoiceSVG(record) {
  const inv = record.invoice;
  const audit = record.audit;
  const hasTotalErr = Math.abs(Number(audit.diferenca_total || 0)) >= 0.01;
  const lowDue = Number(inv.field_confidences?.data_vencimento ?? 1) < 0.82;
  const lowTax = Number(inv.field_confidences?.impostos ?? 1) < 0.82;

  const stampColor =
    record.status === "APROVADA" ? "#10B981" : record.status === "REVISAO_ALERTA" ? "#F59E0B" : "#F43F5E";
  const stampText =
    record.status === "APROVADA" ? "AUDITADA • OK" : record.status === "REVISAO_ALERTA" ? "REVISÃO • ALERTA" : "BLOQUEADA • DIVERGÊNCIA";

  const itemsRows = (inv.itens || [])
    .slice(0, 5)
    .map((it, i) => {
      const y = 264 + i * 28;
      return `
        <rect x="24" y="${y - 16}" width="512" height="24" rx="4" fill="${i % 2 === 0 ? "#F8FAFC" : "#FFFFFF"}" />
        <text x="32" y="${y}" font-size="10" fill="#0F172A" font-family="Inter, sans-serif">${esc(it.descricao.slice(0, 44))}</text>
        <text x="355" y="${y}" font-size="10" fill="#334155" text-anchor="end" font-family="JetBrains Mono, monospace">${Number(it.quantidade).toFixed(0)}</text>
        <text x="440" y="${y}" font-size="10" fill="#334155" text-anchor="end" font-family="JetBrains Mono, monospace">${esc(fmtBRL(it.valor_unitario))}</text>
        <text x="528" y="${y}" font-size="10" font-weight="600" fill="#0F172A" text-anchor="end" font-family="JetBrains Mono, monospace">${esc(fmtBRL(it.valor_total_item))}</text>
      `;
    })
    .join("");

  return `
  <svg viewBox="0 0 560 560" width="100%" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Visualizacao fiscal de ${esc(inv.numero_nota)}">
    <defs>
      <filter id="ocrBlur"><feGaussianBlur stdDeviation="1.4" /></filter>
    </defs>
    <!-- Papel Fiscal -->
    <rect x="4" y="4" width="552" height="552" rx="12" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5" />

    <!-- Cabecalho DANFE / NFS-e -->
    <rect x="20" y="20" width="520" height="72" rx="8" fill="#F1F5F9" stroke="#CBD5E1" />
    <text x="34" y="44" font-size="11" font-weight="700" fill="#3B82F6" font-family="Inter, sans-serif">${esc(inv.tipo_documento)} • DOCUMENTO AUXILIAR FISCAL</text>
    <text x="34" y="65" font-size="14" font-weight="800" fill="#0F172A" font-family="Inter, sans-serif">${esc(inv.fornecedor_nome.slice(0, 38))}</text>
    <text x="34" y="82" font-size="10.5" fill="#475569" font-family="JetBrains Mono, monospace">CNPJ: ${esc(inv.fornecedor_cnpj_cpf)}</text>

    <!-- Carimbo de Status -->
    <g transform="translate(370, 32)">
      <rect width="156" height="44" rx="8" fill="${stampColor}" fill-opacity="0.12" stroke="${stampColor}" stroke-width="1.5" />
      <text x="78" y="20" font-size="9" font-weight="700" fill="${stampColor}" text-anchor="middle" font-family="Inter, sans-serif">${esc(inv.numero_nota)}</text>
      <text x="78" y="34" font-size="9.5" font-weight="800" fill="${stampColor}" text-anchor="middle" font-family="JetBrains Mono, monospace">${stampText}</text>
    </g>

    <!-- Chave de Acesso & Codigo de Barras Simulado -->
    <rect x="20" y="104" width="520" height="46" rx="6" fill="#F8FAFC" stroke="#E2E8F0" />
    <text x="32" y="121" font-size="8.5" font-weight="700" fill="#64748B" font-family="Inter, sans-serif">CHAVE DE ACESSO / PROTOCOLO OCR (${Math.round(inv.confianca_ocr * 100)}% CONFIANCA)</text>
    <text x="32" y="138" font-size="10" fill="#0F172A" font-family="JetBrains Mono, monospace">3526 1212 3456 7800 0195 5500 1000 0448 2110 9823 4412</text>

    <!-- Tomador + Datas -->
    <rect x="20" y="162" width="320" height="58" rx="6" fill="#FFFFFF" stroke="#E2E8F0" />
    <text x="32" y="179" font-size="8.5" font-weight="700" fill="#64748B" font-family="Inter, sans-serif">DESTINATARIO / TOMADOR</text>
    <text x="32" y="196" font-size="11.5" font-weight="700" fill="#0F172A" font-family="Inter, sans-serif">${esc(inv.cliente_nome)}</text>
    <text x="32" y="211" font-size="10" fill="#475569" font-family="JetBrains Mono, monospace">CNPJ: ${esc(inv.cliente_cnpj_cpf || "11.222.333/0001-81")}</text>

    <rect x="350" y="162" width="190" height="58" rx="6" fill="${lowDue ? "#FFFBEB" : "#FFFFFF"}" stroke="${lowDue ? "#F59E0B" : "#E2E8F0"}" stroke-width="${lowDue ? "2" : "1"}" />
    <text x="362" y="179" font-size="8.5" font-weight="700" fill="#64748B" font-family="Inter, sans-serif">EMISSAO / VENCIMENTO</text>
    <text x="362" y="196" font-size="10.5" fill="#0F172A" font-family="JetBrains Mono, monospace">Emis: ${esc(inv.data_emissao)}</text>
    <text x="362" y="212" font-size="10.5" fill="${lowDue ? "#B45309" : "#0F172A"}" font-family="JetBrains Mono, monospace" ${lowDue ? 'filter="url(#ocrBlur)"' : ""}>Venc: ${esc(inv.data_vencimento || "N/A")}</text>
    ${lowDue ? '<text x="532" y="177" font-size="8" font-weight="800" fill="#D97706" text-anchor="end" font-family="Inter, sans-serif">OCR 74%</text>' : ""}

    <!-- Tabela de Itens -->
    <text x="24" y="240" font-size="9" font-weight="700" fill="#64748B" font-family="Inter, sans-serif">DESCRICAO DOS PRODUTOS / SERVICOS</text>
    <text x="355" y="240" font-size="9" font-weight="700" fill="#64748B" text-anchor="end" font-family="Inter, sans-serif">QTD</text>
    <text x="440" y="240" font-size="9" font-weight="700" fill="#64748B" text-anchor="end" font-family="Inter, sans-serif">UNIT.</text>
    <text x="528" y="240" font-size="9" font-weight="700" fill="#64748B" text-anchor="end" font-family="Inter, sans-serif">TOTAL</text>
    <line x1="20" y1="246" x2="540" y2="246" stroke="#CBD5E1" />
    ${itemsRows}

    <!-- Totais & Bounding Box de Auditoria -->
    <rect x="20" y="424" width="166" height="58" rx="8" fill="#F8FAFC" stroke="#E2E8F0" />
    <text x="32" y="444" font-size="8.5" font-weight="700" fill="#64748B" font-family="Inter, sans-serif">SUBTOTAL ITENS</text>
    <text x="32" y="468" font-size="15" font-weight="700" fill="#0F172A" font-family="JetBrains Mono, monospace">${esc(fmtBRL(inv.subtotal_itens))}</text>

    <rect x="196" y="424" width="160" height="58" rx="8" fill="${lowTax ? "#FFFBEB" : "#F8FAFC"}" stroke="${lowTax ? "#F59E0B" : "#E2E8F0"}" stroke-width="${lowTax ? "2" : "1"}" />
    <text x="208" y="444" font-size="8.5" font-weight="700" fill="#64748B" font-family="Inter, sans-serif">IMPOSTOS / DESC.</text>
    <text x="208" y="468" font-size="14" font-weight="700" fill="${lowTax ? "#B45309" : "#0F172A"}" font-family="JetBrains Mono, monospace">${esc(fmtBRL(inv.impostos?.total_impostos || 0))}</text>
    ${lowTax ? '<text x="348" y="442" font-size="8" font-weight="800" fill="#D97706" text-anchor="end" font-family="Inter, sans-serif">OCR 76%</text>' : ""}

    <rect x="366" y="424" width="174" height="58" rx="8" fill="${hasTotalErr ? "#FFF1F2" : "#ECFDF5"}" stroke="${hasTotalErr ? "#F43F5E" : "#10B981"}" stroke-width="2" />
    <text x="378" y="444" font-size="8.5" font-weight="800" fill="${hasTotalErr ? "#E11D48" : "#059669"}" font-family="Inter, sans-serif">${hasTotalErr ? "TOTAL DECLARADO (ERRO!)" : "TOTAL DECLARADO (OK)"}</text>
    <text x="378" y="468" font-size="16" font-weight="800" fill="${hasTotalErr ? "#BE123C" : "#065F46"}" font-family="JetBrains Mono, monospace">${esc(fmtBRL(inv.valor_total_declarado))}</text>

    <!-- Rodape de Auditoria -->
    <rect x="20" y="496" width="520" height="42" rx="8" fill="#0B111E" />
    <text x="34" y="514" font-size="9" font-weight="700" fill="#94A3B8" font-family="Inter, sans-serif">MOTOR NEXUS AUDIT • ${esc(record.provider_used.toUpperCase())}</text>
    <text x="34" y="529" font-size="10" font-weight="600" fill="${stampColor}" font-family="JetBrains Mono, monospace">${esc(audit.resumo.slice(0, 74))}</text>
  </svg>`;
}
