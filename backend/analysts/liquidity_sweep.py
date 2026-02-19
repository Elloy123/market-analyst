"""
💥 Liquidity Sweep Analyst — Detecta varridas de liquidez e stop hunts.
"""
from typing import Dict, Any, List, Optional
from .base import BaseAnalyst, AnalysisResult


class LiquiditySweepAnalyst(BaseAnalyst):
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.name = "LiquiditySweep"
        self.price_history: List[Dict] = []

    def _on_tick(self, tick: Dict[str, Any]):
        self.price_history.append({"price": tick.get("price", 0), "volume": tick.get("volume", 0),
                                   "ts": tick.get("timestamp", 0), "side": tick.get("side", "")})
        if len(self.price_history) > self.buffer_size:
            self.price_history.pop(0)
        if len(self.price_history) >= 100:
            self.is_ready = True

    def analyze_region(self, price: float, time_start: float, time_end: float) -> AnalysisResult:
        ticks = self.get_ticks_in_range(time_start, time_end)
        if len(ticks) < 5:
            return AnalysisResult(self.name, time_end, price, "DADOS_INSUFICIENTES", 0.0, description="Poucos ticks.")

        prices = [t["price"] for t in ticks]
        p_start, p_end, p_max, p_min = prices[0], prices[-1], max(prices), min(prices)
        p_range = p_max - p_min
        if p_range == 0:
            return AnalysisResult(self.name, time_end, price, "SEM_SWEEP", 0.5, description="Sem movimento de preço.")

        time_span = ticks[-1].get("timestamp", 0) - ticks[0].get("timestamp", 0)
        speed = p_range / time_span if time_span > 0 else 0
        max_vol_tick = max(ticks, key=lambda t: t["volume"])

        reach_high = (p_max - p_start) / p_range
        reject_high = (p_max - p_end) / p_range
        reach_low = (p_start - p_min) / p_range
        reject_low = (p_end - p_min) / p_range

        n = len(ticks)
        vol_first = sum(t["volume"] for t in ticks[:n // 3])
        vol_last = sum(t["volume"] for t in ticks[2 * n // 3:])

        details = {"price_start": round(p_start, 6), "price_end": round(p_end, 6), "price_max": round(p_max, 6),
                   "price_min": round(p_min, 6), "range": round(p_range, 6), "speed": round(speed, 6),
                   "max_tick_vol": round(max_vol_tick["volume"], 4), "ticks": n}

        sweep_th = self.config.get("sweep_rejection", 0.5)

        if reach_high > 0.7 and reject_high > sweep_th:
            return AnalysisResult(self.name, time_end, price, "SWEEP_ALTA", min(0.95, 0.5 + reject_high * 0.4), details,
                f"Varrida para CIMA! Subiu até {p_max:.6f}, rejeitou {reject_high:.0%}. Stop Hunt provável.")
        if reach_low > 0.7 and reject_low > sweep_th:
            return AnalysisResult(self.name, time_end, price, "SWEEP_BAIXA", min(0.95, 0.5 + reject_low * 0.4), details,
                f"Varrida para BAIXO! Caiu até {p_min:.6f}, recuperou {reject_low:.0%}. Stop Hunt provável.")
        if reject_high < 0.2 and vol_last > vol_first:
            return AnalysisResult(self.name, time_end, price, "BREAKOUT_REAL", 0.7, details,
                f"Breakout real. Preço rompeu e continuou com volume crescente.")
        return AnalysisResult(self.name, time_end, price, "SEM_SWEEP", 0.5, details,
            f"Movimento normal. Range: {p_range:.6f}.")

    def get_realtime_status(self) -> Dict[str, Any]:
        if not self.is_ready:
            return {"status": "warmup"}
        return {"status": "active", "tracked_ticks": len(self.price_history)}
