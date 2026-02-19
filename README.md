# 🎯 Market Analyst — Sistema de Análise por Marcação

## Conceito

Você opera normalmente no gráfico. Quando quer entender **por que** o preço se moveu,
marca o ponto no gráfico e **5 analistas especializados** te explicam o que aconteceu:

> "O preço subiu por **excesso de demanda** (Ask:Bid 3.2x), com **absorção de compra**
> detectada em 45% das micro-janelas. Sem sweep de liquidez. Stacking de imbalance S3
> confirmando pressão compradora institucional."

## Arquitetura

```
┌─────────────────┐     ┌──────────────────────────┐     ┌──────────────────────┐
│  Binance WS     │────▶│  Analyst Orchestrator     │────▶│  Frontend (Canvas)   │
│  (ticks reais)  │     │                          │     │                      │
│                 │     │  🔄 DeltaFlow            │     │  📊 Gráfico Footprint│
│  Substituir por │     │  🛡️ Absorption           │     │  📍 Marcação interativa│
│  MT5 depois     │     │  💥 LiquiditySweep       │     │  📋 Painel de análise │
│                 │     │  🔥 Imbalance/Stacking   │     │  📜 Histórico        │
│                 │     │  📊 VolumeProfile         │     │                      │
└─────────────────┘     └──────────────────────────┘     └──────────────────────┘
     Binance WS              ws://localhost:8766            http://localhost:8000
```

## Os 5 Analistas

| Analista | O que faz | Exemplo de resposta |
|----------|-----------|---------------------|
| 🔄 **DeltaFlow** | Classifica se foi excesso de demanda, ausência de oferta, etc. | "Excesso de demanda — Ask:Bid 3.2x, delta +0.85" |
| 🛡️ **Absorption** | Detecta absorção institucional via micro-janelas 100ms | "Absorção de COMPRA em 45% das janelas — institucional absorvendo" |
| 💥 **LiquiditySweep** | Identifica varridas de stops vs breakouts reais | "Sweep para CIMA! Rejeitou 72% do range após spike" |
| 🔥 **Imbalance** | Detecta desequilíbrios diagonais e stacking (estilo YuCluster) | "Stacking S4 de compra! 4 níveis consecutivos Ask >> Bid" |
| 📊 **VolumeProfile** | POC, HVN, LVN — onde está a concentração | "Preço no POC (maior volume). Perfil P — compradores no controle" |

## Marcações Disponíveis

- 💥 **Quebra de Liquidez** — Marca onde você vê uma possível varrida de stops
- 🛡️ **Absorção** — Marca onde parece ter absorção institucional
- 🔥 **Imbalance** — Marca zona de desequilíbrio forte
- 🎯 **Ponto de Entrada** — Marca onde entraria no trade
- ❓ **O que houve aqui?** — Análise completa de qualquer ponto

## Como usar

### 1. Instalar dependências

```bash
cd backend
pip install websockets --break-system-packages
```

### 2. Rodar o backend

```bash
python websocket_server.py
```

### 3. Abrir o frontend

Abra `frontend/index.html` no navegador (ou sirva com qualquer servidor HTTP).

### 4. Conectar e marcar

1. Clique **▶ CONECTAR**
2. Espere os clusters formarem
3. Selecione uma ferramenta na barra lateral (💥, 🛡️, 🔥, 🎯 ou ❓)
4. Clique e arraste no gráfico para selecionar uma região
5. O painel lateral mostra a análise dos 5 analistas

## Estrutura do Projeto

```
market-analyst/
├── backend/
│   ├── websocket_server.py          # Servidor WebSocket
│   ├── analyst_orchestrator.py      # Orquestrador (coordena analistas)
│   ├── binance_feed.py              # Feed de ticks da Binance
│   └── analysts/                    # Pasta dos analistas
│       ├── base.py                  # Classe base (BaseAnalyst)
│       ├── delta_flow.py            # 🔄 Fluxo de Delta
│       ├── absorption.py            # 🛡️ Absorção
│       ├── liquidity_sweep.py       # 💥 Quebra de Liquidez
│       ├── imbalance.py             # 🔥 Imbalance/Stacking
│       └── volume_profile.py        # 📊 Volume Profile
├── frontend/
│   └── index.html                   # Frontend Canvas completo
└── README.md
```

## Próximos Passos

### Fase 2 — ML Real
- [ ] Coletar dados rotulados (você marca e classifica)
- [ ] Treinar Random Forest com as features dos analistas
- [ ] Substituir regras por modelo treinado

### Fase 3 — Integração MT5
- [ ] Substituir BinanceFeed por MT5Feed (via MetaTrader5 Python)
- [ ] Ajustar price_step por ativo (XAUUSD=0.50, USTEC=1.0)
- [ ] Sincronizar com ImbalanceChart principal

### Fase 4 — IA Generativa
- [ ] Integrar LLM para gerar explicações em linguagem natural
- [ ] "O preço subiu porque..." baseado nos dados dos analistas
