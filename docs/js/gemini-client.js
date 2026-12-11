// Dual-Mode OCR Client: Auto-detecta FastAPI local (/api/health) ou usa BYOK Gemini API direto no navegador

const BROWSER_OCR_PROMPT = `Voce e um auditor fiscal especialista em notas fiscais brasileiras (NF-e, NFS-e, faturas, boletos e recibos).
Extraia TODOS os campos. NUNCA corrija o valor_total_declarado: transcreva o valor exato impresso no documento para que o motor matematico valide.
Retorne APENAS JSON valido com:
{"numero_nota":"string","serie":"1","tipo_documento":"NF-e","data_emissao":"YYYY-MM-DD","data_vencimento":"YYYY-MM-DD","fornecedor_nome":"string","fornecedor_cnpj_cpf":"00.000.000/0000-00","cliente_nome":"string","cliente_cnpj_cpf":"00.000.000/0000-00","moeda":"BRL","itens":[{"descricao":"string","quantidade":1,"valor_unitario":100.0,"valor_total_item":100.0}],"impostos":{"icms":0,"iss":0,"pis_cofins":0,"outros":0,"total_impostos":0},"desconto":0,"frete":0,"subtotal_itens":100.0,"valor_total_declarado":100.0,"confianca_ocr":0.94,"field_confidences":{"fornecedor_cnpj_cpf":0.95,"valor_total_declarado":0.96},"observacoes":null}`;

export async function detectLocalBackend() {
  try {
    const res = await fetch("/api/health", { signal: AbortSignal.timeout(1500) });
    if (res.ok) {
      const data = await res.json();
      return data?.service === "nexus-invoice-ocr";
    }
  } catch {
    return false;
  }
  return false;
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const res = String(reader.result || "");
      resolve(res.split(",")[1] || "");
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

export async function extractWithLocalBackend(file, apiKey) {
  const form = new FormData();
  form.append("file", file);
  if (apiKey) form.append("gemini_api_key", apiKey);
  const res = await fetch("/api/v1/extract", { method: "POST", body: form });
  if (!res.ok) throw new Error(`Falha no backend local (${res.status})`);
  const data = await res.json();
  return data.record;
}

export async function extractWithBrowserGemini(file, apiKey) {
  const started = performance.now();
  const base64 = await fileToBase64(file);
  const mimeType = file.type || (file.name.toLowerCase().endsWith(".pdf") ? "application/pdf" : "image/jpeg");
  const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(apiKey)}`;

  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      contents: [
        {
          parts: [
            { inline_data: { mime_type: mimeType, data: base64 } },
            { text: BROWSER_OCR_PROMPT }
          ]
        }
      ],
      generationConfig: {
        response_mime_type: "application/json",
        temperature: 0.1
      }
    })
  });

  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Gemini API (${res.status}): ${errText.slice(0, 160)}`);
  }

  const json = await res.json();
  const rawText = json?.candidates?.[0]?.content?.parts?.[0]?.text || "{}";
  const parsed = JSON.parse(rawText);
  return {
    invoice: parsed,
    provider_used: "gemini-2.5-flash (BYOK Browser)",
    processing_time_ms: Math.round(performance.now() - started)
  };
}
