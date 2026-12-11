import { SAMPLE_INVOICES } from "./samples.js";
import { auditInvoice, fmtBRL, round2 } from "./auditor-engine.js";
import { renderInvoiceSVG } from "./invoice-svg.js";
import { detectLocalBackend, extractWithBrowserGemini, extractWithLocalBackend } from "./gemini-client.js";

const state = {
  backendOnline: false,
  apiKey: sessionStorage.getItem("nexus_gemini_key") || "",
  activeTab: "dashboard",
  records: [],
  selectedId: "INV-2026-002", // Destaca a fatura com erro proposital logo de cara na revisao
  undoSnapshot: null,
  undoTimer: null
};

const CHART_SERIES = [
  { day: "Seg", volume: 18420, count: 6, blocked: 1 },
  { day: "Ter", volume: 24150, count: 9, blocked: 0 },
  { day: "Qua", volume: 31800, count: 11, blocked: 2 },
  { day: "Qui", volume: 22940, count: 8, blocked: 1 },
  { day: "Sex", volume: 26675.5, count: 4, blocked: 2 }
];

function hydrateSamples() {
  return SAMPLE_INVOICES.map((s) => {
    const clone = JSON.parse(JSON.stringify(s));
    const audit = auditInvoice(clone.invoice);
    return {
      ...clone,
      status: audit.status,
      tier: audit.tier,
      audit,
      audit_trail: [
        {
          timestamp: clone.created_at,
          actor: `OCR (${clone.provider_used})`,
          action: "EXTRACTED_AND_AUDITED",
          details: audit.resumo
        }
      ]
    };
  });
}

/* ---------- Radial Theme Wipe (Dark Navy <-> Warm Minimal Light) ---------- */
function initThemeToggle() {
  const btn = document.getElementById("themeToggle");
  const saved = localStorage.getItem("nexus_theme") || "dark";
  document.documentElement.setAttribute("data-theme", saved);
  updateThemeIcon(saved);

  btn.addEventListener("click", (e) => {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    const apply = () => {
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("nexus_theme", next);
      updateThemeIcon(next);
    };

    if (!document.startViewTransition || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      apply();
      return;
    }

    const x = e.clientX || window.innerWidth - 40;
    const y = e.clientY || 30;
    const maxR = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
    const transition = document.startViewTransition(apply);
    transition.ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${maxR}px at ${x}px ${y}px)`] },
        { duration: 480, easing: "cubic-bezier(0.22, 1, 0.36, 1)", pseudoElement: "::view-transition-new(root)" }
      );
    });
  });
}

function updateThemeIcon(theme) {
  const btn = document.getElementById("themeToggle");
  btn.textContent = theme === "dark" ? "☀️" : "🌙";
  btn.title = theme === "dark" ? "Alternar para Warm Minimal Light" : "Alternar para Executive Dark Navy";
}

/* ---------- Sliding Pill Navigation ---------- */
function moveSlidePill(activeBtn) {
  const pill = document.getElementById("slidePill");
  if (!pill || !activeBtn) return;
  pill.style.width = `${activeBtn.offsetWidth}px`;
  pill.style.transform = `translateX(${activeBtn.offsetLeft - 4}px)`;
}

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    const isAct = btn.dataset.tab === tabName;
    btn.classList.toggle("active", isAct);
    if (isAct) moveSlidePill(btn);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
  if (tabName === "review") renderReviewWorkspace();
  if (tabName === "approved") renderApprovedTable();
  animateVisibleCards();
}

function animateVisibleCards() {
  if (window.gsap && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const activePanel = document.querySelector(".tab-panel.active");
    if (!activePanel) return;
    const targets = activePanel.querySelectorAll(".stagger-item");
    if (targets.length) {
      window.gsap.fromTo(
        targets,
        { y: 12, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.38, stagger: 0.04, ease: "power3.out", overwrite: "auto" }
      );
    }
  }
}

/* ---------- KPIs & Interactive Luminous Hover-Dot Chart ---------- */
function renderKPIs() {
  const total = state.records.length;
  const approved = state.records.filter((r) => r.status === "APROVADA");
  const review = state.records.filter((r) => r.status === "REVISAO_CRITICA" || r.status === "REVISAO_ALERTA");
  const critical = state.records.filter((r) => r.status === "REVISAO_CRITICA");
  const totalValue = state.records.reduce((acc, r) => acc + Number(r.invoice.valor_total_declarado || 0), 0);
  const blockedDiff = critical.reduce((acc, r) => acc + Math.abs(Number(r.audit.diferenca_total || 0)), 0);

  document.getElementById("kpiTotal").textContent = total;
  document.getElementById("kpiVolume").textContent = fmtBRL(totalValue);
  document.getElementById("kpiApproved").textContent = approved.length;
  document.getElementById("kpiReview").textContent = review.length;
  document.getElementById("kpiBlockedSub").textContent =
    blockedDiff > 0 ? `${fmtBRL(blockedDiff)} em divergencias bloqueadas` : "Nenhuma divergencia pendente";

  document.getElementById("navCountReview").textContent = review.length;
  document.getElementById("navCountApproved").textContent = approved.length;
}

function renderInteractiveChart() {
  const container = document.getElementById("chartContainer");
  const tooltip = document.getElementById("chartTooltip");
  if (!container) return;

  const w = 520, h = 150, padX = 28, padY = 20;
  const maxVal = Math.max(...CHART_SERIES.map((d) => d.volume)) * 1.15;
  const points = CHART_SERIES.map((d, i) => {
    const x = padX + (i * (w - padX * 2)) / (CHART_SERIES.length - 1);
    const y = h - padY - (d.volume / maxVal) * (h - padY * 2);
    return { ...d, x, y };
  });

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
  const areaPath = `${linePath} L ${points[points.length - 1].x} ${h - padY} L ${points[0].x} ${h - padY} Z`;

  container.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" width="100%" height="100%" style="overflow:visible">
      <defs>
        <linearGradient id="chartFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#3B82F6" stop-opacity="0.34" />
          <stop offset="100%" stop-color="#3B82F6" stop-opacity="0.0" />
        </linearGradient>
        <filter id="dotGlow"><feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="#3B82F6" /></filter>
      </defs>
      <path d="${areaPath}" fill="url(#chartFill)" />
      <path d="${linePath}" fill="none" stroke="#3B82F6" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
      <line id="chartGuide" x1="0" y1="${padY}" x2="0" y2="${h - padY}" stroke="rgba(148,163,184,0.35)" stroke-dasharray="3 3" opacity="0" />
      ${points
        .map(
          (p, i) => `
          <text x="${p.x}" y="${h - 4}" text-anchor="middle" font-size="10" fill="var(--text-muted)" font-family="Inter, sans-serif">${p.day}</text>
          <circle class="chart-dot" data-idx="${i}" cx="${p.x}" cy="${p.y}" r="5" fill="#3B82F6" stroke="#0B111E" stroke-width="2" filter="url(#dotGlow)" style="cursor:pointer" />
          <circle class="chart-hit" data-idx="${i}" cx="${p.x}" cy="${p.y}" r="18" fill="transparent" style="cursor:pointer" />
        `
        )
        .join("")}
    </svg>
  `;

  const guide = container.querySelector("#chartGuide");
  container.querySelectorAll(".chart-hit").forEach((hit) => {
    hit.addEventListener("mouseenter", () => {
      const p = points[Number(hit.dataset.idx)];
      guide.setAttribute("x1", p.x);
      guide.setAttribute("x2", p.x);
      guide.setAttribute("opacity", "1");
      tooltip.innerHTML = `
        <div style="font-weight:700;margin-bottom:2px">${p.day} • ${p.count} faturas</div>
        <div class="tabular" style="color:var(--cobalt);font-weight:700">${fmtBRL(p.volume)}</div>
        <div style="font-size:11px;color:${p.blocked > 0 ? "var(--rose)" : "var(--emerald)"}">${p.blocked > 0 ? `${p.blocked} bloqueada(s) na auditoria` : "100% aprovadas"}</div>
      `;
      const leftPct = (p.x / w) * 100;
      const topPct = (p.y / h) * 100;
      tooltip.style.left = `${leftPct}%`;
      tooltip.style.top = `${topPct}%`;
      tooltip.style.opacity = "1";
    });
    hit.addEventListener("mouseleave", () => {
      guide.setAttribute("opacity", "0");
      tooltip.style.opacity = "0";
    });
  });
}

/* ---------- Dashboard Cards (4 Clickable Samples + Uploaded) ---------- */
function badgeFor(status) {
  if (status === "APROVADA") return `<span class="badge badge-green">● Aprovada</span>`;
  if (status === "REVISAO_ALERTA") return `<span class="badge badge-amber">▲ Revisão (Alerta)</span>`;
  if (status === "REJEITADA") return `<span class="badge badge-red">✕ Rejeitada</span>`;
  return `<span class="badge badge-red">■ Bloqueada (Erro)</span>`;
}

function renderDashboardCards() {
  const grid = document.getElementById("samplesGrid");
  grid.innerHTML = state.records
    .map((rec) => {
      const inv = rec.invoice;
      const tierCls = rec.tier === "VERMELHO" ? "tier-red" : rec.tier === "AMARELO" ? "tier-amber" : "tier-green";
      const alertCls = rec.tier === "VERMELHO" ? "red" : rec.tier === "AMARELO" ? "amber" : "green";
      return `
        <article class="invoice-card stagger-item ${tierCls}" data-id="${rec.id}">
          <div class="card-top">
            ${badgeFor(rec.status)}
            <span class="tabular" style="font-size:11px;color:var(--text-secondary)">OCR ${Math.round(inv.confianca_ocr * 100)}%</span>
          </div>
          <div>
            <div class="card-vendor">${inv.fornecedor_nome}</div>
            <div class="card-meta tabular">${inv.numero_nota} • ${inv.data_emissao}</div>
          </div>
          <div class="card-amount tabular">${fmtBRL(inv.valor_total_declarado)}</div>
          <div class="card-alert ${alertCls}">${rec.audit.resumo}</div>
          <div style="margin-top:auto;display:flex;justify-content:space-between;align-items:center;font-size:11.5px;color:var(--text-secondary)">
            <span>${rec.provider_used.split(" ")[0]}</span>
            <span style="color:var(--cobalt);font-weight:600">Auditar →</span>
          </div>
        </article>
      `;
    })
    .join("");

  grid.querySelectorAll(".invoice-card").forEach((card) => {
    card.addEventListener("click", () => {
      state.selectedId = card.dataset.id;
      switchTab("review");
    });
  });
}

/* ---------- Split-Screen Review Queue (Tab 2) ---------- */
function renderReviewWorkspace() {
  const sidebar = document.getElementById("queueSidebar");
  const viewer = document.getElementById("docViewerCanvas");
  const inspector = document.getElementById("inspectorPanel");

  if (!state.records.find((r) => r.id === state.selectedId) && state.records.length) {
    state.selectedId = state.records[0].id;
  }

  sidebar.innerHTML = state.records
    .map((rec) => {
      const isSel = rec.id === state.selectedId;
      return `
        <div class="queue-item ${isSel ? "selected" : ""}" data-id="${rec.id}">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
            ${badgeFor(rec.status)}
            <span class="tabular" style="font-size:11px;color:var(--text-secondary)">${rec.invoice.numero_nota}</span>
          </div>
          <div style="font-weight:700;font-size:13px;margin-bottom:2px">${rec.invoice.fornecedor_nome}</div>
          <div class="tabular" style="font-size:13px;color:var(--text-secondary)">${fmtBRL(rec.invoice.valor_total_declarado)}</div>
        </div>
      `;
    })
    .join("");

  sidebar.querySelectorAll(".queue-item").forEach((el) => {
    el.addEventListener("click", () => {
      state.selectedId = el.dataset.id;
      renderReviewWorkspace();
    });
  });

  const rec = state.records.find((r) => r.id === state.selectedId);
  if (!rec) return;

  viewer.innerHTML = renderInvoiceSVG(rec);

  const inv = rec.invoice;
  const audit = rec.audit;
  const diffColor = Math.abs(audit.diferenca_total) >= 0.01 ? "var(--rose)" : "var(--emerald)";

  inspector.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
      <div>
        <div style="font-weight:800;font-size:16px">${inv.fornecedor_nome}</div>
        <div style="font-size:12px;color:var(--text-secondary)">${rec.filename} • ${rec.provider_used} (${rec.processing_time_ms}ms)</div>
      </div>
      ${badgeFor(rec.status)}
    </div>

    <div class="math-summary">
      <div>
        <div class="field-label">Calculado (Motor)</div>
        <div class="tabular" style="font-size:16px;font-weight:700">${fmtBRL(audit.total_calculado)}</div>
      </div>
      <div>
        <div class="field-label">Declarado na Nota</div>
        <div class="tabular" style="font-size:16px;font-weight:700">${fmtBRL(inv.valor_total_declarado)}</div>
      </div>
      <div>
        <div class="field-label">Divergência</div>
        <div class="tabular" style="font-size:16px;font-weight:800;color:${diffColor}">${fmtBRL(audit.diferenca_total)}</div>
      </div>
    </div>

    ${
      audit.findings.length
        ? `<div class="finding-list">${audit.findings
            .map((f) => `<div class="finding-item ${f.severidade}"><strong>[${f.codigo}]</strong> ${f.mensagem}</div>`)
            .join("")}</div>`
        : `<div class="card-alert green">✓ Nenhuma divergência matemática ou cadastral. Nota pronta para exportação ERP.</div>`
    }

    <div class="form-grid">
      <div>
        <label class="field-label" for="editCnpj">CNPJ / CPF Fornecedor</label>
        <input id="editCnpj" class="input input-mono" value="${inv.fornecedor_cnpj_cpf || ""}" />
      </div>
      <div>
        <label class="field-label" for="editVenc">Data de Vencimento</label>
        <input id="editVenc" class="input input-mono" value="${inv.data_vencimento || ""}" />
      </div>
      <div>
        <label class="field-label" for="editImpostos">Total de Impostos (R$)</label>
        <input id="editImpostos" type="number" step="0.01" class="input input-mono" value="${Number(inv.impostos?.total_impostos || 0).toFixed(2)}" />
      </div>
      <div>
        <label class="field-label" for="editTotal">Total Declarado (R$)</label>
        <input id="editTotal" type="number" step="0.01" class="input input-mono" value="${Number(inv.valor_total_declarado || 0).toFixed(2)}" />
      </div>
    </div>

    <div style="overflow-x:auto">
      <table class="items-table">
        <thead>
          <tr><th>Item</th><th style="text-align:right">Qtd</th><th style="text-align:right">Unit.</th><th style="text-align:right">Total</th></tr>
        </thead>
        <tbody>
          ${(inv.itens || [])
            .map(
              (it) => `
              <tr>
                <td>${it.descricao}</td>
                <td class="tabular" style="text-align:right">${Number(it.quantidade).toFixed(0)}</td>
                <td class="tabular" style="text-align:right">${fmtBRL(it.valor_unitario)}</td>
                <td class="tabular" style="text-align:right;font-weight:600">${fmtBRL(it.valor_total_item)}</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>

    <div style="display:flex;gap:8px;flex-wrap:wrap">
      ${
        Math.abs(audit.diferenca_total) >= 0.01
          ? `<button id="btnAutoFixMath" class="btn btn-primary">✨ Corrigir Total p/ ${fmtBRL(audit.total_calculado)} & Re-auditar</button>`
          : ""
      }
      <button id="btnSaveReaudit" class="btn btn-emerald">✓ Salvar & Re-auditar</button>
      <button id="btnForceApprove" class="btn">Aprovar Manualmente</button>
      <button id="btnReject" class="btn btn-rose">Rejeitar</button>
    </div>

    <div>
      <div class="field-label">Trilha de Auditoria</div>
      <div class="trail-list">
        ${(rec.audit_trail || [])
          .slice()
          .reverse()
          .map(
            (ev) =>
              `<div class="trail-entry"><strong>${ev.actor}</strong> • ${ev.action}: ${ev.details}</div>`
          )
          .join("")}
      </div>
    </div>
  `;

  document.getElementById("btnAutoFixMath")?.addEventListener("click", () => {
    document.getElementById("editTotal").value = Number(audit.total_calculado).toFixed(2);
    applyInspectorEdit(rec.id, "Correcao automatica do total para coincidir com soma auditada");
  });
  document.getElementById("btnSaveReaudit").addEventListener("click", () => {
    applyInspectorEdit(rec.id, "Campos revisados e re-auditados pelo analista");
  });
  document.getElementById("btnForceApprove").addEventListener("click", () => {
    changeRecordStatus(rec.id, "APROVADA", "VERDE", "Aprovacao manual na fila de revisao");
  });
  document.getElementById("btnReject").addEventListener("click", () => {
    changeRecordStatus(rec.id, "REJEITADA", "VERMELHO", "Fatura rejeitada por divergencia fiscal");
  });
}

function captureUndo(label) {
  state.undoSnapshot = JSON.stringify(state.records);
  const pill = document.getElementById("undoPill");
  document.getElementById("undoText").textContent = label;
  pill.classList.add("visible");
  clearTimeout(state.undoTimer);
  state.undoTimer = setTimeout(() => {
    pill.classList.remove("visible");
    state.undoSnapshot = null;
  }, 5000);
}

async function applyInspectorEdit(recordId, reason) {
  const rec = state.records.find((r) => r.id === recordId);
  if (!rec) return;
  captureUndo(`Fatura ${rec.invoice.numero_nota} re-auditada`);

  const cnpj = document.getElementById("editCnpj").value.trim();
  const venc = document.getElementById("editVenc").value.trim();
  const impTotal = round2(document.getElementById("editImpostos").value);
  const totalDecl = round2(document.getElementById("editTotal").value);

  rec.invoice.fornecedor_cnpj_cpf = cnpj;
  rec.invoice.data_vencimento = venc || null;
  rec.invoice.valor_total_declarado = totalDecl;
  // Mantem coerencia dos impostos se usuario ajustou total de impostos
  const diffTax = round2(impTotal - Number(rec.invoice.impostos?.total_impostos || 0));
  if (diffTax !== 0) {
    rec.invoice.impostos.outros = round2(Number(rec.invoice.impostos.outros || 0) + diffTax);
    rec.invoice.impostos.total_impostos = impTotal;
  }
  rec.invoice.confianca_ocr = Math.max(Number(rec.invoice.confianca_ocr || 0.9), 0.96);
  if (rec.invoice.field_confidences) {
    Object.keys(rec.invoice.field_confidences).forEach((k) => {
      rec.invoice.field_confidences[k] = Math.max(Number(rec.invoice.field_confidences[k]), 0.96);
    });
  }

  rec.audit = auditInvoice(rec.invoice);
  rec.status = rec.audit.status;
  rec.tier = rec.audit.tier;
  rec.audit_trail.push({
    timestamp: new Date().toISOString(),
    actor: "Analista Financeiro",
    action: "EDITED_AND_REAUDITED",
    details: `${reason} → ${rec.status}`
  });

  if (state.backendOnline) {
    try {
      await fetch(`/api/v1/queue/${encodeURIComponent(recordId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          fornecedor_cnpj_cpf: cnpj,
          data_vencimento: venc || null,
          valor_total_declarado: totalDecl,
          impostos: rec.invoice.impostos,
          human_verified_fields: true
        })
      });
    } catch {
      /* fallback client-side ja atualizado */
    }
  }

  refreshAll();
}

async function changeRecordStatus(recordId, status, tier, reason) {
  const rec = state.records.find((r) => r.id === recordId);
  if (!rec) return;
  captureUndo(`Fatura ${rec.invoice.numero_nota} marcada como ${status}`);
  rec.status = status;
  rec.tier = tier;
  rec.audit_trail.push({
    timestamp: new Date().toISOString(),
    actor: "Analista Financeiro",
    action: status === "APROVADA" ? "MANUAL_APPROVE" : "MANUAL_REJECT",
    details: reason
  });

  if (state.backendOnline) {
    const ep = status === "APROVADA" ? "approve" : "reject";
    fetch(`/api/v1/queue/${encodeURIComponent(recordId)}/${ep}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ actor: "Analista Financeiro", reason })
    }).catch(() => {});
  }
  refreshAll();
}

/* ---------- Approved & Export Tab (Tab 3) ---------- */
function renderApprovedTable() {
  const tbody = document.getElementById("approvedTbody");
  const approved = state.records.filter((r) => r.status === "APROVADA");
  if (!approved.length) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:24px;color:var(--text-secondary)">Nenhuma fatura aprovada ainda.</td></tr>`;
    return;
  }
  tbody.innerHTML = approved
    .map(
      (r) => `
      <tr class="stagger-item">
        <td class="tabular" style="font-weight:700">${r.invoice.numero_nota}</td>
        <td>${r.invoice.fornecedor_nome}</td>
        <td class="tabular">${r.invoice.fornecedor_cnpj_cpf}</td>
        <td class="tabular">${r.invoice.data_emissao}</td>
        <td class="tabular">${fmtBRL(r.invoice.impostos?.total_impostos || 0)}</td>
        <td class="tabular" style="font-weight:700;color:var(--emerald)">${fmtBRL(r.invoice.valor_total_declarado)}</td>
        <td><span class="badge badge-green">● Pronta p/ ERP</span></td>
      </tr>`
    )
    .join("");
}

function downloadBlob(content, mime, filename) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function exportRecords(fmt) {
  const approved = state.records.filter((r) => r.status === "APROVADA");
  if (!approved.length) {
    alert("Aprove ao menos uma fatura antes de exportar.");
    return;
  }
  if (state.backendOnline) {
    window.location.href = `/api/v1/export?fmt=${fmt}&status=APROVADA`;
    return;
  }

  const stamp = new Date().toISOString().slice(0, 10);
  if (fmt === "json") {
    downloadBlob(JSON.stringify({ exported_at: new Date().toISOString(), invoices: approved }, null, 2), "application/json", `nexus_aprovadas_${stamp}.json`);
    return;
  }
  const header = ["ID", "Nota", "Fornecedor", "CNPJ", "Emissao", "Vencimento", "Subtotal", "Impostos", "Desconto", "Total", "Confianca"];
  const rows = approved.map((r) => [
    r.id,
    r.invoice.numero_nota,
    `"${r.invoice.fornecedor_nome}"`,
    r.invoice.fornecedor_cnpj_cpf,
    r.invoice.data_emissao,
    r.invoice.data_vencimento || "",
    String(r.audit.soma_itens_calculada.toFixed(2)).replace(".", ","),
    String(Number(r.invoice.impostos?.total_impostos || 0).toFixed(2)).replace(".", ","),
    String(Number(r.invoice.desconto || 0).toFixed(2)).replace(".", ","),
    String(Number(r.invoice.valor_total_declarado).toFixed(2)).replace(".", ","),
    `${Math.round(r.invoice.confianca_ocr * 100)}%`
  ]);
  const csv = "\ufeff" + [header.join(";"), ...rows.map((r) => r.join(";"))].join("\r\n");
  downloadBlob(csv, "text/csv;charset=utf-8", `nexus_aprovadas_${stamp}.${fmt === "xlsx" ? "csv" : "csv"}`);
}

/* ---------- Real File Upload (FastAPI Local OR BYOK Browser Gemini) ---------- */
async function handleFileUpload(file) {
  if (!file) return;
  const statusEl = document.getElementById("uploadStatus");
  statusEl.textContent = `Processando "${file.name}" via OCR Multimodal...`;
  statusEl.style.color = "var(--cobalt)";

  try {
    let newRec;
    if (state.backendOnline) {
      newRec = await extractWithLocalBackend(file, state.apiKey);
    } else if (state.apiKey) {
      const res = await extractWithBrowserGemini(file, state.apiKey);
      const audit = auditInvoice(res.invoice);
      newRec = {
        id: `INV-${Math.random().toString(16).slice(2, 8).toUpperCase()}`,
        filename: file.name,
        provider_used: res.provider_used,
        processing_time_ms: res.processing_time_ms,
        created_at: new Date().toISOString(),
        status: audit.status,
        tier: audit.tier,
        invoice: res.invoice,
        audit,
        audit_trail: [
          { timestamp: new Date().toISOString(), actor: res.provider_used, action: "EXTRACTED_AND_AUDITED", details: audit.resumo }
        ]
      };
    } else {
      statusEl.textContent = "Informe sua Gemini API Key (BYOK) abaixo ou inicie o backend local para processar arquivos reais.";
      statusEl.style.color = "var(--amber)";
      document.getElementById("byokInput").focus();
      return;
    }

    state.records.unshift(newRec);
    state.selectedId = newRec.id;
    statusEl.textContent = `✓ "${file.name}" auditada -> ${newRec.status}`;
    statusEl.style.color = newRec.status === "APROVADA" ? "var(--emerald)" : "var(--rose)";
    refreshAll();
    switchTab("review");
  } catch (err) {
    statusEl.textContent = `Erro no OCR: ${err.message}`;
    statusEl.style.color = "var(--rose)";
  }
}

function refreshAll() {
  renderKPIs();
  renderDashboardCards();
  if (state.activeTab === "review") renderReviewWorkspace();
  if (state.activeTab === "approved") renderApprovedTable();
}

async function init() {
  initThemeToggle();
  state.backendOnline = await detectLocalBackend();

  const modeBadge = document.getElementById("modeBadge");
  if (state.backendOnline) {
    modeBadge.innerHTML = `<span class="dot"></span> FastAPI Local (Híbrido)`;
    try {
      const res = await fetch("/api/v1/queue");
      const data = await res.json();
      state.records = data.items || hydrateSamples();
    } catch {
      state.records = hydrateSamples();
    }
  } else {
    modeBadge.innerHTML = `<span class="dot byok"></span> GitHub Pages • Modo BYOK`;
    state.records = hydrateSamples();
  }

  // BYOK Key Input
  const byokInput = document.getElementById("byokInput");
  byokInput.value = state.apiKey;
  document.getElementById("btnSaveKey").addEventListener("click", () => {
    state.apiKey = byokInput.value.trim();
    if (state.apiKey) {
      sessionStorage.setItem("nexus_gemini_key", state.apiKey);
      document.getElementById("uploadStatus").textContent = "✓ Gemini API Key salva na sessão (BYOK pronto para JPG/PNG/PDF).";
      document.getElementById("uploadStatus").style.color = "var(--emerald)";
    } else {
      sessionStorage.removeItem("nexus_gemini_key");
    }
  });

  // Upload Dropzone
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("fileInput");
  dropzone.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", (e) => handleFileUpload(e.target.files[0]));
  dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    handleFileUpload(e.dataTransfer.files[0]);
  });

  // Nav tabs
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  window.addEventListener("resize", () => moveSlidePill(document.querySelector(".nav-btn.active")));

  // Undo Pill
  document.getElementById("btnUndo").addEventListener("click", () => {
    if (!state.undoSnapshot) return;
    state.records = JSON.parse(state.undoSnapshot);
    state.undoSnapshot = null;
    document.getElementById("undoPill").classList.remove("visible");
    refreshAll();
  });

  // Export buttons
  document.getElementById("btnExportCsv").addEventListener("click", () => exportRecords("csv"));
  document.getElementById("btnExportXlsx").addEventListener("click", () => exportRecords("xlsx"));
  document.getElementById("btnExportJson").addEventListener("click", () => exportRecords("json"));
  document.getElementById("btnResetSamples").addEventListener("click", () => {
    state.records = hydrateSamples();
    state.selectedId = "INV-2026-002";
    refreshAll();
  });

  renderInteractiveChart();
  refreshAll();
  requestAnimationFrame(() => {
    moveSlidePill(document.querySelector(".nav-btn.active"));
    animateVisibleCards();
  });
}

init();
