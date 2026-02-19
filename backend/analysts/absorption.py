"""
🛡️ Absorption Analyst — Detecta absorções institucionais.
"""
from typing import Dict, Any, List, Optional
from .base import BaseAnalyst, AnalysisResult


class AbsorptionAnalyst(BaseAnalyst):
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.name = "Absorption"
        self.micro_windows: List[Dict] = []
        self.current_window: Dict = self._new_window()
        self.window_ms = self.config.get("window_ms", 100)

    def _new_window(self):
        return {"start_time": 0, "vol_ask": 0, "vol_bid": 0, "price_start": 0, "price_end": 0, "ticks": 0}

    def _on_tick(self, tick: Dict[str, Any]):
        ts, price, volume, side = tick.get("timestamp", 0), tick.get("price", 0), tick.get("volume", 0), tick.get("side", "")
        if self.current_window["ticks"] == 0:
            self.current_window["start_time"] = ts
            self.current_window["price_start"] = price

        elapsed_ms = (ts - self.current_window["start_time"]) * 1000
        if elapsed_ms >= self.window_ms and self.current_window["ticks"] > 0:
            self.current_window["price_end"] = price
            self.micro_windows.append(self.current_window.copy())
            if len(self.micro_windows) > 5000:
                self.micro_windows.pop(0)
            self.current_window = self._new_window()
            self.current_window["start_time"] = ts
            self.current_window["price_start"] = price

        if side == "buy":
            self.current_window["vol_ask"] += volume
        else:
            self.current_window["vol_bid"] += volume
        self.current_window["price_end"] = price
        self.current_window["ticks"] += 1
        if len(self.micro_windows) >= 50:
            self.is_ready = True

    def analyze_region(self, price: float, time_start: float, time_end: float) -> AnalysisResult:
        windows = [w for w in self.micro_windows if time_start <= w["start_time"] <= time_end]
        if len(windows) < 3:
            return AnalysisResult(self.name, time_end, price, "DADOS_INSUFICIENTES", 0.0, description="Poucas micro-janelas.")

        abs_buy = abs_sell = 0
        total = len(windows)
        for w in windows:
            delta = w["vol_ask"] - w["vol_bid"]
            total_vol = w["vol_ask"] + w["vol_bid"]
            if total_vol == 0:
                continue
            pct = abs(delta) / total_vol
            pm = w["price_end"] - w["price_start"]
            if delta < 0 and pct > 0.3 and pm >= 0:
                abs_buy += 1
            if delta > 0 and pct > 0.3 and pm <= 0:
                abs_sell += 1

        total_ask = sum(w["vol_ask"] for w in windows)
        total_bid = sum(w["vol_bid"] for w in windows)
        total_delta = total_ask - total_bid
        bp = abs_buy / total
        sp = abs_sell / total
        details = {"total_ask": round(total_ask, 4), "total_bid": round(total_bid, 4),
                   "delta": round(total_delta, 4), "abs_buy_pct": round(bp, 3), "abs_sell_pct": round(sp, 3)}

        if bp > 0.3:
            return AnalysisResult(self.name, time_end, price, "ABSORCAO_COMPRA", min(0.95, 0.5 + bp), details,
                f"Absorção de COMPRA! {abs_buy}/{total} janelas ({bp:.0%}) com vendas absorvidas. Institucional comprando.")
        elif sp > 0.3:
            return AnalysisResult(self.name, time_end, price, "ABSORCAO_VENDA", min(0.95, 0.5 + sp), details,
                f"Absorção de VENDA! {abs_sell}/{total} janelas ({sp:.0%}) com compras absorvidas. Institucional vendendo.")
        else:
            return AnalysisResult(self.name, time_end, price, "SEM_ABSORCAO", 0.6, details,
                f"Sem absorção significativa. Delta: {total_delta:+.4f}.")

    def get_realtime_status(self) -> Dict[str, Any]:
        if not self.is_ready:
            return {"status": "warmup"}
        recent = self.micro_windows[-20:]
        absorptions = sum(1 for w in recent if (w["vol_ask"] - w["vol_bid"] < 0 and w["price_end"] >= w["price_start"])
                         or (w["vol_ask"] - w["vol_bid"] > 0 and w["price_end"] <= w["price_start"]))
        return {"status": "active", "recent_absorptions": absorptions, "total_windows": len(recent)}
