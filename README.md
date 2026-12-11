# Nexus Invoice OCR — Sistema Inteligente de Processamento e Auditoria de Faturas

<p align="left">
  <a href="https://lcszero44-cell.github.io/nexus-invoice-ocr/"><img src="https://img.shields.io/badge/Live_Demo-GitHub_Pages-10B981?style=for-the-badge&logo=githubpages&logoColor=white" alt="Live Demo"></a>
  <img src="https://img.shields.io/badge/Python-3.11+-3B82F6?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/FastAPI-REST_API-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Pydantic_v2-Strict_Schema-E92063?style=for-the-badge" alt="Pydantic v2">
  <img src="https://img.shields.io/badge/Gemini_Multimodal-Ollama_%2F_Tesseract-F59E0B?style=for-the-badge" alt="Multimodal OCR">
</p>

**[🇧🇷 Português](#-visão-geral) | [🇺🇸 English](#-english-overview)**

---

## 🇧🇷 Visão Geral

O **Nexus Invoice OCR** é um sistema de engenharia de IA aplicada a operações financeiras (**Zero-Trust Financial AI**) que lê imagens (`JPG`, `PNG`, `WEBP`) e `PDFs` de notas fiscais e faturas, extrai dados estruturados sob schemas rigorosos (`Pydantic v2`), **audita matematicamente cada centavo** e isola automaticamente qualquer divergência ou baixa confiança em uma **Fila de Revisão Humana** antes de liberar a exportação para ERP (`CSV`, `Excel .xlsx` e `JSON`).

> **🔗 Teste agora no navegador (sem instalar nada):** [https://lcszero44-cell.github.io/nexus-invoice-ocr/](https://lcszero44-cell.github.io/nexus-invoice-ocr/)  
> Inclui **4 faturas reais de demonstração** (com uma fatura contendo erro proposital de **R$ 240,00** para testar o bloqueio automático e a correção em tempo real) + modo **BYOK (Bring Your Own Key)** com Gemini direto no navegador.

---

## Arquitetura do Pipeline

```mermaid
flowchart LR
    A["Upload JPG / PNG / PDF"] --> B["OCR Router Multimodal"]
    B --> B1["1. Gemini 2.5 Flash (JSON Schema)"]
    B1 -. Fallback .-> B2["2. Ollama Vision Local"]
    B2 -. Fallback .-> B3["3. Tesseract + Parser BR"]
    B1 & B2 & B3 --> C["Pydantic v2 + Decimal Engine"]
    C --> D{"Auditoria Matematica & CNPJ"}
    D -- "0 erros & Conf. >= 88%" --> E["Aprovada Automaticamente (Verde)"]
    D -- "Conf. 70-87% / Alerta" --> F["Fila de Revisao Humana (Amarelo)"]
    D -- "Divergencia >= R$ 0,01 ou Doc Invalido" --> G["Bloqueio Critico (Vermelho)"]
    F & G --> H["Correcao Inline + Re-Auditoria + Trilha"]
    H --> E
    E --> I["Exportacao 1-Clique: CSV / Excel / JSON"]
```

---

## Regras de Auditoria Matemática & Semáforo de Risco

Toda nota passa por validação determinística com `Decimal` (precisão exata de centavos — zero erro de ponto flutuante):

1. **Integridade por Item:** `round(quantidade × valor_unitario, 2) == valor_total_item`
2. **Subtotal dos Itens:** `Σ(valor_total_item) == subtotal_itens`
3. **Soma de Tributos:** `ICMS + ISS + PIS/COFINS + Outros == total_impostos`
4. **Total Final da Nota:** `subtotal_itens + total_impostos + frete - desconto == valor_total_declarado`
5. **Validação Cadastral:** Dígitos verificadores Módulo 11 de **CNPJ (14 dígitos)** e **CPF (11 dígitos)**
6. **Consistência de Datas:** Formato válido (`YYYY-MM-DD` ou `DD/MM/YYYY`) e `data_vencimento >= data_emissao`

| Semáforo | Status | Critério Determinístico | Ação no Fluxo |
| :--- | :--- | :--- | :--- |
| 🟢 **Verde** | `APROVADA` | `0` divergências matemáticas (`R$ 0,00`), CNPJ/CPF válido e confiança OCR `>= 88%` | Aprovação automática e liberação imediata para exportação ERP |
| 🟡 **Amarelo** | `REVISAO_ALERTA` | Sem erro matemático, porém confiança OCR entre `70%` e `87%` ou campo secundário borrado | Isolada na Fila de Revisão Humana com destaque visual no campo |
| 🔴 **Vermelho** | `REVISAO_CRITICA` | Qualquer divergência de centavos (`>= R$ 0,01`), CNPJ/CPF inválido, data incoerente ou confiança `< 70%` | Bloqueio obrigatório até edição/re-auditoria humana registrada em trilha |

---

## Instalação Local em 1 Clique (Windows)

```bash
git clone https://github.com/lcszero44-cell/nexus-invoice-ocr.git
cd nexus-invoice-ocr
```

1. Dê um duplo clique em **`Iniciar_Nexus_OCR.bat`** (ele cria o `.venv`, instala as dependências, gera `.env` a partir de `.env.example`, inicia a API FastAPI e abre `http://127.0.0.1:8000` automaticamente).
2. *(Opcional)* Adicione sua `GEMINI_API_KEY` no arquivo `.env` ou diretamente na barra superior da interface (modo **BYOK**).
3. Sem chave da API? O pipeline faz fallback automático para **Ollama Vision local** (`llama3.2-vision`) ou **Tesseract OCR + Parser BR**.

### Executar Testes Unitários

```bash
.venv\Scripts\python.exe -m pytest backend/test_audit.py -v
```

---

## 🇺🇸 English Overview

**Nexus Invoice OCR** is an end-to-end **Zero-Trust Financial AI** invoice processing and auditing system built with **FastAPI**, **Pydantic v2**, and a **Multimodal OCR Cascade** (`Gemini 2.5 Flash` → local `Ollama Vision` → `Tesseract + Regex`).

### Key Capabilities
- **Strict Structured Extraction:** Enforces typed Pydantic v2 schemas for tax IDs (Brazilian CNPJ/CPF Mod-11), dates, line items, taxes, discounts, and totals.
- **Deterministic Penny-Exact Math Audit:** Uses `Decimal` arithmetic to verify every line item, tax breakdown, subtotal, and grand total. Even a `R$ 0.01` discrepancy blocks auto-approval.
- **Human-in-the-Loop Review Queue:** Routes invoices into Green (Auto-Approved), Amber (Low-Confidence Alert), and Red (Critical Discrepancy) tiers with inline editing, live re-auditing, 5-second Undo, and audit trail logging.
- **1-Click ERP Export:** Export approved batches to **JSON**, **PT-BR Excel CSV (UTF-8 BOM)**, and **XLSX** (multi-sheet workbook).
- **Live Browser Demo + BYOK:** Try it instantly at **[https://lcszero44-cell.github.io/nexus-invoice-ocr/](https://lcszero44-cell.github.io/nexus-invoice-ocr/)** — includes 4 interactive sample invoices (featuring an intentional `R$ 240.00` discrepancy) plus client-side Bring-Your-Own-Key Gemini OCR for real JPG/PNG/PDF uploads.

---

Desenvolvido por **Lucas Rocha** — Engenharia de IA aplicada a negócios.  
🔗 Portfólio: [https://lcszero44-cell.github.io/](https://lcszero44-cell.github.io/)
