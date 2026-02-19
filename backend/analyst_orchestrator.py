"""
🎯 Analyst Orchestrator — Coordena todos os analistas de mercado.
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
from analysts import (
    BaseAnalyst, AnalysisResult,
    DeltaFlowAnalyst, AbsorptionAnalyst, LiquiditySweepAnalyst,
    ImbalanceAnalyst, VolumeProfileAnalyst,
)

ANALYST_REGISTRY = {
    "delta_flow": DeltaFlowAnalyst,
    "absorption": AbsorptionAnalyst,
    "liquidity_sweep": LiquiditySweepAnalyst,
    "imbalance": ImbalanceAnalyst,
    "volume_profile": VolumeProfileAnalyst,
}

ANALYST_INFO = {
    "delta_flow": {"id": "delta_flow", "name": "🔄 Fluxo de Delta", "emoji": "🔄",
                   "description": "Analisa oferta vs demanda"},
    "absorption": {"id": "absorption", "name": "🛡️ Absorção", "emoji": "🛡️",
                   "description": "Detecta absorção institucional"},
    "liquidity_sweep": {"id": "liquidity_sweep", "name": "💥 Quebra de Liquidez", "emoji": "💥",
                        "description": "Identifica varridas de stops"},
    "imbalance": {"id": "imbalance", "name": "🔥 Imbalance/Stacking", "emoji": "🔥",
                  "description": "Desequilíbrios diagonais estilo YuCluster"},
    "volume_profile": {"id": "volume_profile", "name": "📊 Volume Profile", "emoji": "📊",
                       "description": "POC, HVN, LVN"},
}

MARKER_TYPES = {
    "liquidity_break": {"label": "💥 Quebra de Liquidez", "color": "#FF6B35", "description": "Varrida de stops"},
    "absorption_zone": {"label": "🛡️ Absorção", "color": "#4ECDC4", "description": "Absorção institucional"},
    "imbalance_zone": {"label": "🔥 Imbalance", "color": "#FFD93D", "description": "Desequilíbrio forte"},
    "entry_point": {"label": "🎯 Ponto de Entrada", "color": "#45B7D1", "description": "Entrada de trade"},
    "question": {"label": "❓ O que houve aqui?", "color": "#C084FC", "description": "Análise completa"},
}


class AnalystOrchestrator:
    def __init__(self, analyst_names: Optional[List[str]] = None,
                 config: Optional[Dict[str, Any]] = None, symbol: str = "BTCUSDT"):
        self.config = config or {}
        self.symbol = symbol
        self.analysts: Dict[str, BaseAnalyst] = {}
        self.tick_count = 0
        self.markers: List[Dict] = []
        self.analysis_history: List[Dict] = []

        for name in (analyst_names or list(ANALYST_REGISTRY.keys())):
            if name in ANALYST_REGISTRY:
                self.analysts[name] = ANALYST_REGISTRY[name](self.config.get(name, {}))
        print(f"🎯 Orchestrator: {len(self.analysts)} analistas — {list(self.analysts.keys())}")

    def feed_tick(self, tick: Dict[str, Any]):
        self.tick_count += 1
        for a in self.analysts.values():
            a.feed_tick(tick)

    def analyze_marker(self, marker_type: str, price: float, time_start: float, time_end: float) -> Dict[str, Any]:
        marker_info = MARKER_TYPES.get(marker_type, MARKER_TYPES["question"])
        results = []
        for name, analyst in self.analysts.items():
            try:
                r = analyst.analyze_region(price, time_start, time_end)
                results.append({"analyst": name, "info": ANALYST_INFO.get(name, {}),
                               "classification": r.classification, "confidence": r.confidence,
                               "description": r.description, "details": r.details})
            except Exception as e:
                results.append({"analyst": name, "error": str(e)})

        synthesis = self._synthesize(results)
        report = {"marker_type": marker_type, "marker_info": marker_info, "price": price,
                  "time_start": time_start, "time_end": time_end, "timestamp": datetime.now().isoformat(),
                  "analysts": results, "synthesis": synthesis, "tick_count_at_analysis": self.tick_count}
        self.markers.append({"type": marker_type, "price": price, "time": time_end})
        self.analysis_history.append(report)
        return report

    def _synthesize(self, results: List[Dict]) -> Dict[str, Any]:
        valid = [r for r in results if "error" not in r and r.get("confidence", 0) > 0]
        if not valid:
            return {"summary": "Dados insuficientes.", "confidence": 0.0, "dominant_narrative": "indefinido"}
        best = max(valid, key=lambda r: r.get("confidence", 0))
        high = [r for r in valid if r.get("confidence", 0) > 0.7]
        if len(high) >= 2:
            summary = "📋 ANÁLISE COMBINADA:\n" + "\n".join(f"  • {r['description']}" for r in high)
            avg = sum(r["confidence"] for r in high) / len(high)
        else:
            summary = f"📋 {best['description']}\n  (Confiança: {best['confidence']:.0%} — {best['analyst']})"
            avg = best["confidence"]
        return {"summary": summary, "confidence": round(avg, 3), "dominant_narrative": best["classification"],
                "agreeing_analysts": len(high), "total_analysts": len(valid)}

    def get_realtime_status(self) -> Dict[str, Any]:
        statuses = {}
        for name, a in self.analysts.items():
            statuses[name] = {**ANALYST_INFO.get(name, {}), **a.get_realtime_status()}
        return {"tick_count": self.tick_count, "analysts": statuses, "markers_count": len(self.markers)}

    def get_marker_types(self) -> Dict:
        return MARKER_TYPES

    def get_analyst_info(self) -> Dict:
        return ANALYST_INFO

    def reset(self):
        for a in self.analysts.values():
            a.reset()
        self.tick_count = 0
        self.markers.clear()
        self.analysis_history.clear()
