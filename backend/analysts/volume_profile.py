"""
📊 Volume Profile Analyst — POC, HVN, LVN.
"""
from typing import Dict, Any, Optional
from collections import defaultdict
from .base import BaseAnalyst, AnalysisResult


class VolumeProfileAnalyst(BaseAnalyst):
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.name = "VolumeProfile"
        self.price_step = self.config.get("price_step", 0.0001)
        self.levels: Dict[float, float] = defaultdict(float)

    def _p2l(self, price: float) -> float:
        return round(round(price / self.price_step) * self.price_step, 8)

    def _on_tick(self, tick: Dict[str, Any]):
        self.levels[self._p2l(tick.get("price", 0))] += tick.get("volume", 0)
        if len(self.levels) >= 10:
            self.is_ready = True

    def analyze_region(self, price: float, time_start: float, time_end: float) -> AnalysisResult:
        ticks = self.get_ticks_in_range(time_start, time_end)
        if len(ticks) < 5:
            return AnalysisResult(self.name, time_end, price, "DADOS_INSUFICIENTES", 0.0, description="Poucos ticks.")

        profile = defaultdict(float)
        for t in ticks:
            profile[self._p2l(t["price"])] += t["volume"]
        if not profile:
            return AnalysisResult(self.name, time_end, price, "DADOS_INSUFICIENTES", 0.0, description="Sem volume.")

        sorted_lvs = sorted(profile.items(), key=lambda x: x[1], reverse=True)
        total_vol = sum(v for _, v in sorted_lvs)
        avg_vol = total_vol / len(sorted_lvs)
        poc_level, poc_volume = sorted_lvs[0]
        poc_pct = poc_volume / total_vol if total_vol > 0 else 0
        hvn = [(l, v) for l, v in sorted_lvs if v > avg_vol * 1.5]
        lvn = [(l, v) for l, v in sorted_lvs if 0 < v < avg_vol * 0.3]
        marked = self._p2l(price)
        dist_poc = abs(marked - poc_level) / self.price_step

        all_prices = sorted([l for l, _ in sorted_lvs])
        mid = (all_prices[0] + all_prices[-1]) / 2 if len(all_prices) >= 2 else poc_level
        shape = "P (topo)" if poc_level > mid else "b (base)" if poc_level < mid else "D (centro)"

        details = {"poc_level": poc_level, "poc_volume": round(poc_volume, 4), "poc_pct": round(poc_pct, 3),
                   "hvn_count": len(hvn), "lvn_count": len(lvn), "levels": len(sorted_lvs), "shape": shape}

        if dist_poc <= 2:
            return AnalysisResult(self.name, time_end, price, "POC_REJECTION", min(0.9, 0.5 + poc_pct), details,
                f"Preço no POC ({poc_level:.6f})! Maior volume ({poc_pct:.0%}). Perfil {shape}.")
        if any(abs(marked - l) <= 1 for l, _ in lvn):
            return AnalysisResult(self.name, time_end, price, "LVN_BREAKOUT", 0.7, details,
                f"Zona LOW VOLUME — vácuo de liquidez. POC em {poc_level:.6f}.")
        if any(abs(marked - l) <= 2 for l, _ in hvn):
            return AnalysisResult(self.name, time_end, price, "HVN_SUPPORT", 0.65, details,
                f"Zona HIGH VOLUME — suporte/resistência forte. POC em {poc_level:.6f}.")
        return AnalysisResult(self.name, time_end, price, "VOLUME_CLUSTER", 0.5, details,
            f"POC em {poc_level:.6f} ({poc_pct:.0%}). {len(hvn)} HVNs, {len(lvn)} LVNs. Perfil {shape}.")

    def get_realtime_status(self) -> Dict[str, Any]:
        if not self.is_ready:
            return {"status": "warmup"}
        sl = sorted(self.levels.items(), key=lambda x: x[1], reverse=True)
        poc = sl[0] if sl else (0, 0)
        return {"status": "active", "poc_level": poc[0], "poc_volume": round(poc[1], 4), "levels": len(self.levels)}

    def reset(self):
        super().reset()
        self.levels.clear()
