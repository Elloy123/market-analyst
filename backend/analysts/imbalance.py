"""
🔥 Imbalance Analyst — Desequilíbrios diagonais e stacking (estilo YuCluster).
"""
from typing import Dict, Any, List, Optional
from collections import defaultdict
from .base import BaseAnalyst, AnalysisResult


class ImbalanceAnalyst(BaseAnalyst):
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.name = "Imbalance"
        self.price_step = self.config.get("price_step", 0.0001)
        self.imbalance_ratio = self.config.get("imbalance_ratio", 3.0)
        self.levels: Dict[float, Dict] = defaultdict(lambda: {"ask": 0.0, "bid": 0.0})

    def _p2l(self, price: float) -> float:
        return round(round(price / self.price_step) * self.price_step, 8)

    def _on_tick(self, tick: Dict[str, Any]):
        level = self._p2l(tick.get("price", 0))
        vol = tick.get("volume", 0)
        if tick.get("side") == "buy":
            self.levels[level]["ask"] += vol
        else:
            self.levels[level]["bid"] += vol
        if len(self.levels) >= 5:
            self.is_ready = True

    def analyze_region(self, price: float, time_start: float, time_end: float) -> AnalysisResult:
        ticks = self.get_ticks_in_range(time_start, time_end)
        if len(ticks) < 5:
            return AnalysisResult(self.name, time_end, price, "DADOS_INSUFICIENTES", 0.0, description="Poucos ticks.")

        rl = defaultdict(lambda: {"ask": 0.0, "bid": 0.0})
        for t in ticks:
            lv = self._p2l(t["price"])
            if t.get("side") == "buy":
                rl[lv]["ask"] += t["volume"]
            else:
                rl[lv]["bid"] += t["volume"]

        sorted_lvs = sorted(rl.keys())
        if len(sorted_lvs) < 2:
            return AnalysisResult(self.name, time_end, price, "DADOS_INSUFICIENTES", 0.0, description="Poucos níveis.")

        buy_imbs, sell_imbs = [], []
        for i in range(1, len(sorted_lvs)):
            cur, prev = sorted_lvs[i], sorted_lvs[i - 1]
            ask_cur, bid_prev = rl[cur]["ask"], rl[prev]["bid"]
            bid_cur = rl[cur]["bid"]

            if bid_prev > 0 and ask_cur / bid_prev >= self.imbalance_ratio:
                buy_imbs.append({"level": cur, "ratio": round(ask_cur / bid_prev, 1)})
            elif bid_prev == 0 and ask_cur > 0:
                buy_imbs.append({"level": cur, "ratio": float("inf"), "zero_side": True})

            if i < len(sorted_lvs) - 1:
                ask_next = rl[sorted_lvs[i + 1]]["ask"]
                if ask_next > 0 and bid_cur / ask_next >= self.imbalance_ratio:
                    sell_imbs.append({"level": cur, "ratio": round(bid_cur / ask_next, 1)})
                elif ask_next == 0 and bid_cur > 0:
                    sell_imbs.append({"level": cur, "ratio": float("inf"), "zero_side": True})

        bs = self._stacking(buy_imbs, sorted_lvs)
        ss = self._stacking(sell_imbs, sorted_lvs)
        details = {"buy_imbalances": len(buy_imbs), "sell_imbalances": len(sell_imbs),
                   "buy_stacking": bs, "sell_stacking": ss, "total_levels": len(sorted_lvs)}

        if bs >= 3:
            return AnalysisResult(self.name, time_end, price, "IMBALANCE_COMPRADOR", min(0.95, 0.6 + bs * 0.08), details,
                f"STACKING COMPRA S{bs}! {len(buy_imbs)} imbalances, {bs} consecutivos. Pressão institucional compradora.")
        if ss >= 3:
            return AnalysisResult(self.name, time_end, price, "IMBALANCE_VENDEDOR", min(0.95, 0.6 + ss * 0.08), details,
                f"STACKING VENDA S{ss}! {len(sell_imbs)} imbalances, {ss} consecutivos. Pressão institucional vendedora.")
        if buy_imbs or sell_imbs:
            d = "comprador" if len(buy_imbs) > len(sell_imbs) else "vendedor"
            return AnalysisResult(self.name, time_end, price, "IMBALANCE_ISOLADO", 0.5, details,
                f"Imbalances isolados: {len(buy_imbs)} compra, {len(sell_imbs)} venda. Dominante: {d}.")
        return AnalysisResult(self.name, time_end, price, "SEM_IMBALANCE", 0.6, details,
            f"Fluxo equilibrado em {len(sorted_lvs)} níveis.")

    def _stacking(self, imbs, sorted_lvs):
        if not imbs:
            return 0
        imb_set = set(i["level"] for i in imbs)
        mx = cur = 0
        for lv in sorted_lvs:
            if lv in imb_set:
                cur += 1
                mx = max(mx, cur)
            else:
                cur = 0
        return mx

    def get_realtime_status(self) -> Dict[str, Any]:
        if not self.is_ready:
            return {"status": "warmup"}
        return {"status": "active", "tracked_levels": len(self.levels), "price_step": self.price_step}

    def reset(self):
        super().reset()
        self.levels.clear()
