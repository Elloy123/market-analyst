"""
📡 MT5 Feed — Stream de ticks via MetaTrader 5 (Exness).
"""
import asyncio
import time
from typing import AsyncGenerator, Dict, Any
from datetime import datetime, timedelta

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None
    print("⚠️ MetaTrader5 não instalado. Use: pip install MetaTrader5")

SYM_CFG = {
    "XAUUSD":  {"step": 0.50, "delta_th": 100, "dig": 2, "label": "XAU/USD"},
    "BTCUSD":  {"step": 10.0, "delta_th": 200, "dig": 2, "label": "BTC/USD"},
    "EURUSD":  {"step": 0.0001, "delta_th": 50, "dig": 5, "label": "EUR/USD"},
    "GBPUSD":  {"step": 0.0001, "delta_th": 60, "dig": 5, "label": "GBP/USD"},
    "USDJPY":  {"step": 0.01, "delta_th": 60, "dig": 3, "label": "USD/JPY"},
    "USTEC":   {"step": 1.0, "delta_th": 150, "dig": 2, "label": "USTEC"},
    "US100":   {"step": 1.0, "delta_th": 150, "dig": 2, "label": "US100"},
}


class MT5Feed:
    def __init__(self, symbol: str = "XAUUSD"):
        self.symbol = symbol
        self.connected = False

    def initialize(self) -> bool:
        if mt5 is None:
            return False
        if not mt5.initialize():
            print(f"❌ MT5 falhou: {mt5.last_error()}")
            return False
        info = mt5.account_info()
        if info:
            print(f"✅ MT5: {info.server} | Conta: {info.login} | {info.company}")
        mt5.symbol_select(self.symbol, True)
        sym_info = mt5.symbol_info(self.symbol)
        if sym_info:
            print(f"📊 {self.symbol} | Spread: {sym_info.spread} | Digits: {sym_info.digits}")
            self.connected = True
            return True
        print(f"❌ Símbolo {self.symbol} não disponível")
        return False

    def switch_symbol(self, symbol: str):
        self.symbol = symbol
        if mt5 is not None and self.connected:
            mt5.symbol_select(symbol, True)
        print(f"🔄 Símbolo alterado para: {symbol}")

    def get_history(self, hours: int = 24) -> list:
        if not self.connected or mt5 is None:
            return []
        utc_to = datetime.utcnow()
        utc_from = utc_to - timedelta(hours=hours)
        ticks = mt5.copy_ticks_range(self.symbol, utc_from, utc_to, mt5.COPY_TICKS_ALL)
        if ticks is None or len(ticks) == 0:
            print(f"⚠️ Sem histórico para {self.symbol} ({hours}h)")
            return []

        result = []
        for t in ticks:
            # MT5 retorna numpy structured array — acessar com ['campo']
            bid = float(t['bid'])
            ask = float(t['ask'])
            last_price = float(t['last'])
            vol = int(t['volume'])
            ts_msc = int(t['time_msc'])
            flags = int(t['flags'])

            price = last_price if last_price > 0 else (bid + ask) / 2

            if last_price >= ask and ask > 0:
                side = "buy"
            elif last_price <= bid and bid > 0:
                side = "sell"
            else:
                side = "buy" if (flags & 32) else "sell"

            result.append({
                "timestamp": ts_msc / 1000,
                "price": price,
                "volume": max(1, vol),
                "side": side,
                "bid": bid,
                "ask": ask,
            })

        print(f"📜 Histórico: {len(result)} ticks ({hours}h) — {self.symbol}")
        return result

    async def stream(self) -> AsyncGenerator[Dict[str, Any], None]:
        if not self.connected:
            if not self.initialize():
                print("⚠️ MT5 não disponível. Modo simulação.")
                async for tick in self._simulate():
                    yield tick
                return

        print(f"🔴 Streaming: {self.symbol}")
        last_time = 0
        while True:
            try:
                tick = mt5.symbol_info_tick(self.symbol)
                if tick and tick.time_msc > last_time:
                    last_time = tick.time_msc
                    price = tick.last if tick.last > 0 else (tick.bid + tick.ask) / 2
                    if tick.last >= tick.ask and tick.ask > 0:
                        side = "buy"
                    elif tick.last <= tick.bid and tick.bid > 0:
                        side = "sell"
                    else:
                        side = "buy" if (tick.flags & 32) else "sell"
                    yield {
                        "timestamp": tick.time_msc / 1000,
                        "price": price,
                        "volume": max(1, int(tick.volume)),
                        "side": side,
                        "bid": tick.bid,
                        "ask": tick.ask,
                    }
                await asyncio.sleep(0.01)
            except Exception as e:
                print(f"⚠️ MT5 stream erro: {e}")
                await asyncio.sleep(1)

    async def _simulate(self) -> AsyncGenerator[Dict[str, Any], None]:
        import random
        price = 2650.0 if "XAU" in self.symbol else 1.0850 if "EUR" in self.symbol else 100.0
        cfg = SYM_CFG.get(self.symbol, {"step": 0.0001})
        step = cfg["step"]
        print(f"🔶 SIMULAÇÃO: {self.symbol}")
        while True:
            price += random.choice([-1, 0, 1]) * step
            yield {
                "timestamp": time.time(),
                "price": round(price, 6),
                "volume": random.randint(1, 5),
                "side": random.choice(["buy", "sell"]),
            }
            await asyncio.sleep(random.uniform(0.05, 0.3))

    def shutdown(self):
        if mt5 is not None:
            mt5.shutdown()

    @staticmethod
    def get_symbol_config(symbol: str) -> dict:
        return SYM_CFG.get(symbol, {"step": 0.0001, "delta_th": 50, "dig": 5, "label": symbol})
