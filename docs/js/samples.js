// 4 Faturas de demonstracao (incluindo Fatura 2 com erro proposital de R$ 240,00)
export const SAMPLE_INVOICES = [
  {
    id: "INV-2026-001",
    filename: "NFe_44821_CloudOps_AWS_BR.pdf",
    provider_used: "gemini-2.5-flash",
    processing_time_ms: 820,
    created_at: "2026-12-02T14:22:00Z",
    invoice: {
      numero_nota: "NF-e 44.821",
      serie: "1",
      tipo_documento: "NF-e",
      data_emissao: "2026-12-02",
      data_vencimento: "2026-12-18",
      fornecedor_nome: "CloudOps Infraestrutura & Dados Ltda",
      fornecedor_cnpj_cpf: "12.345.678/0001-95",
      cliente_nome: "Nexus Holdings Tecnologia S.A.",
      cliente_cnpj_cpf: "11.222.333/0001-81",
      moeda: "BRL",
      itens: [
        { descricao: "Cluster Kubernetes Producao (sa-east-1) - Mensal", quantidade: 1, valor_unitario: 2850.0, valor_total_item: 2850.0 },
        { descricao: "PostgreSQL Managed HA + Backups 2TB", quantidade: 1, valor_unitario: 1240.0, valor_total_item: 1240.0 },
        { descricao: "Trafego CDN & WAF Enterprise (5TB)", quantidade: 2, valor_unitario: 185.0, valor_total_item: 370.0 }
      ],
      impostos: { icms: 0, iss: 223.0, pis_cofins: 167.0, outros: 0, total_impostos: 390.0 },
      desconto: 0,
      frete: 0,
      subtotal_itens: 4460.0,
      valor_total_declarado: 4850.0,
      confianca_ocr: 0.98,
      field_confidences: { fornecedor_cnpj_cpf: 0.99, data_emissao: 0.99, data_vencimento: 0.98, itens: 0.98, impostos: 0.97, valor_total_declarado: 0.99 },
      observacoes: "Fatura recorrente de infraestrutura cloud. Pagamento via PIX/Boleto."
    }
  },
  {
    id: "INV-2026-002",
    filename: "NFe_90114_TechHardware_ERRO_SOMA.jpg",
    provider_used: "gemini-2.5-flash",
    processing_time_ms: 940,
    created_at: "2026-12-04T11:05:00Z",
    invoice: {
      numero_nota: "NF-e 90.114",
      serie: "2",
      tipo_documento: "NF-e",
      data_emissao: "2026-12-04",
      data_vencimento: "2026-12-20",
      fornecedor_nome: "Vanguard Hardware & Servidores S.A.",
      fornecedor_cnpj_cpf: "23.456.789/0001-95",
      cliente_nome: "Nexus Holdings Tecnologia S.A.",
      cliente_cnpj_cpf: "11.222.333/0001-81",
      moeda: "BRL",
      itens: [
        { descricao: "Workstation Dell Precision 3680 i9 64GB", quantidade: 2, valor_unitario: 4500.0, valor_total_item: 9000.0 },
        { descricao: "Monitor 4K IPS 27 pol USB-C Hub", quantidade: 3, valor_unitario: 1150.0, valor_total_item: 3450.0 }
      ],
      impostos: { icms: 0, iss: 0, pis_cofins: 0, outros: 0, total_impostos: 0 },
      desconto: 0,
      frete: 0,
      subtotal_itens: 12450.0,
      valor_total_declarado: 12690.0, // ERRO PROPOSITAL: +R$ 240,00 sobre a soma real (12.450,00)
      confianca_ocr: 0.94,
      field_confidences: { fornecedor_cnpj_cpf: 0.98, data_emissao: 0.97, data_vencimento: 0.96, itens: 0.95, impostos: 0.92, valor_total_declarado: 0.96 },
      observacoes: "DEMO: Fatura com divergencia proposital de R$ 240,00 no total para testar o bloqueio automatico."
    }
  },
  {
    id: "INV-2026-003",
    filename: "NFSe_7721_Consultoria_Juridica_Scan.png",
    provider_used: "ollama (llama3.2-vision)",
    processing_time_ms: 1480,
    created_at: "2026-12-06T16:40:00Z",
    invoice: {
      numero_nota: "NFS-e 7.721",
      serie: "U",
      tipo_documento: "NFS-e",
      data_emissao: "2026-12-06",
      data_vencimento: "2026-12-22",
      fornecedor_nome: "Mendes & Duarte Advogados Associados",
      fornecedor_cnpj_cpf: "34.567.890/0001-30",
      cliente_nome: "Nexus Holdings Tecnologia S.A.",
      cliente_cnpj_cpf: "11.222.333/0001-81",
      moeda: "BRL",
      itens: [
        { descricao: "Assessoria Juridica Contratos SaaS & LGPD (18h)", quantidade: 18, valor_unitario: 320.0, valor_total_item: 5760.0 },
        { descricao: "Parecer Tributario ICMS/ISS Operacoes Digitais", quantidade: 1, valor_unitario: 1140.0, valor_total_item: 1140.0 }
      ],
      impostos: { icms: 0, iss: 345.0, pis_cofins: 0, outros: 0, total_impostos: 345.0 },
      desconto: 0,
      frete: 0,
      subtotal_itens: 6900.0,
      valor_total_declarado: 7245.0,
      confianca_ocr: 0.79,
      field_confidences: { fornecedor_cnpj_cpf: 0.93, data_emissao: 0.91, data_vencimento: 0.74, itens: 0.86, impostos: 0.76, valor_total_declarado: 0.92 },
      observacoes: "Digitalizacao com leve desfoque no campo ISS e data de vencimento."
    }
  },
  {
    id: "INV-2026-004",
    filename: "Fatura_3319_TransExpress_Logistica.pdf",
    provider_used: "gemini-2.5-flash",
    processing_time_ms: 760,
    created_at: "2026-12-08T09:15:00Z",
    invoice: {
      numero_nota: "FAT 33.190",
      serie: "1",
      tipo_documento: "Fatura",
      data_emissao: "2026-12-08",
      data_vencimento: "2026-12-28",
      fornecedor_nome: "TransExpress Logistica Corporativa Ltda",
      fornecedor_cnpj_cpf: "45.678.901/0001-75",
      cliente_nome: "Nexus Holdings Tecnologia S.A.",
      cliente_cnpj_cpf: "11.222.333/0001-81",
      moeda: "BRL",
      itens: [
        { descricao: "Frete Expresso Rodoviario SP -> Uberlandia (14 caixas)", quantidade: 1, valor_unitario: 1420.0, valor_total_item: 1420.0 },
        { descricao: "Seguro Carga Eletronica Ad Valorem (0.8%)", quantidade: 1, valor_unitario: 340.5, valor_total_item: 340.5 }
      ],
      impostos: { icms: 210.0, iss: 0, pis_cofins: 0, outros: 0, total_impostos: 210.0 },
      desconto: 80.0,
      frete: 0,
      subtotal_itens: 1760.5,
      valor_total_declarado: 1890.5,
      confianca_ocr: 0.96,
      field_confidences: { fornecedor_cnpj_cpf: 0.98, data_emissao: 0.97, data_vencimento: 0.96, itens: 0.96, impostos: 0.95, valor_total_declarado: 0.98 },
      observacoes: "Desconto fidelidade corporativa de R$ 80,00 aplicado corretamente."
    }
  }
];
