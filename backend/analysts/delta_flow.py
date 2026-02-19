"""
🔄 Delta Flow Analyst — Excesso de demanda, ausência de oferta, etc.
"""
from typing import Dict, Any, List, Optional
from .base import BaseAnalyst, AnalysisResult
import statistics


class DeltaFlowAnalyst(BaseAnalyst):
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.name = "DeltaFlow"
        self.volume_history: List[float] = []
        self.delta_history: List[float] = []
        self.cumulative_delta = 0.0
        self.warmup_ticks = self.config.get("warmup_ticks", 100)

    def _on_tick(self, tick: Dict[str, Any]):
        volume = tick.get("volume", 0)
        side = tick.get("side", "")
        delta = volume if side == "buy" else -volume
        self.cumulative_delta += delta
        self.volume_history.append(volume)
        self.delta_history.append(delta)
        if len(self.volume_history) > self.buffer_size:
            self.volume_history.pop(0)
            self.delta_history.pop(0)
        if len(self.volume_history) >= self.warmup_ticks:
            self.is_ready = True

    def analyze_region(self, price: float, time_start: float, time_end: float) -> AnalysisResult:
        ticks = self.get_ticks_in_range(time_start, time_end)
        if len(ticks) < 3:
            return AnalysisResult(self.name, time_end, price, "DADOS_INSUFICIENTES", 0.0, description="Poucos ticks.")

        vol_ask = sum(t["volume"] for t in ticks if t.get("side") == "buy")
        vol_bid = sum(t["volume"] for t in ticks if t.get("side") == "sell")
        vol_total = vol_ask + vol_bid
        delta = vol_ask - vol_bid
        prices = [t["price"] for t in ticks]
        price_change = prices[-1] - prices[0]

        avg_vol = statistics.mean(self.volume_history) if self.volume_history else vol_total / max(len(ticks), 1)
        vol_per_tick = vol_total / len(ticks)
        vol_ratio = vol_per_tick / avg_vol if avg_vol > 0 else 1.0
        ratio = vol_ask / vol_bid if vol_bid > 0 else float("inf")
        ratio_inv = vol_bid / vol_ask if vol_ask > 0 else float("inf")

        high_ratio = self.config.get("high_ratio", 2.5)
        low_vol = self.config.get("low_vol_ratio", 0.5)

        details = {
            "delta": round(delta, 4), "vol_ask": round(vol_ask, 4), "vol_bid": round(vol_bid, 4),
            "vol_total": round(vol_total, 4), "ratio_ask_bid": round(ratio, 2) if ratio != float("inf") else "∞",
            "price_change": round(price_change, 6), "ticks_count": len(ticks), "vol_ratio_vs_avg": round(vol_ratio, 2),
        }

        if price_change > 0:
            if ratio >= high_ratio and vol_ratio >= 1.0:
                return AnalysisResult(self.name, time_end, price, "EXCESSO_DEMANDA", min(0.95, 0.6 + (ratio - high_ratio) * 0.1), details,
                    f"Compradores agressivos. Ask:Bid={ratio:.1f}x, delta=+{delta:.4f}, volume {vol_ratio:.1f}x acima da média.")
            elif vol_ratio < low_vol:
                return AnalysisResult(self.name, time_end, price, "AUSENCIA_OFERTA", min(0.85, 0.5 + (low_vol - vol_ratio) * 0.5), details,
                    f"Preço subiu com volume BAIXO ({vol_ratio:.1f}x). Vendedores se retiraram.")
            else:
                return AnalysisResult(self.name, time_end, price, "DEMANDA_MODERADA", 0.5, details,
                    f"Preço subiu com delta +{delta:.4f}, volume normal.")
        elif price_change < 0:
            if ratio_inv >= high_ratio and vol_ratio >= 1.0:
                return AnalysisResult(self.name, time_end, price, "EXCESSO_OFERTA", min(0.95, 0.6 + (ratio_inv - high_ratio) * 0.1), details,
                    f"Vendedores agressivos. Bid:Ask={ratio_inv:.1f}x, delta={delta:.4f}.")
            elif vol_ratio < low_vol:
                return AnalysisResult(self.name, time_end, price, "AUSENCIA_DEMANDA", min(0.85, 0.5 + (low_vol - vol_ratio) * 0.5), details,
                    f"Preço caiu com volume BAIXO ({vol_ratio:.1f}x). Compradores se retiraram.")
            else:
                return AnalysisResult(self.name, time_end, price, "OFERTA_MODERADA", 0.5, details,
                    f"Preço caiu com delta {delta:.4f}, volume normal.")
        else:
            return AnalysisResult(self.name, time_end, price, "EQUILIBRIO", 0.4, details,
                f"Preço estável. Delta={delta:.4f}.")

    def get_realtime_status(self) -> Dict[str, Any]:
        if not self.is_ready:
            return {"status": "warmup", "delta": 0}
        recent = self.delta_history[-50:]
        rd = sum(recent)
        return {"status": "active", "cumulative_delta": round(self.cumulative_delta, 4),
                "recent_delta": round(rd, 4), "direction": "BUY" if rd > 0 else "SELL" if rd < 0 else "NEUTRAL"}
