"""
🌐 WebSocket Server — Market Analyst + MT5 Exness
"""
import asyncio
import json
import time
import os
from typing import Set, Dict

try:
    import websockets
except ImportError:
    print("❌ pip install websockets")
    exit(1)

from analyst_orchestrator import AnalystOrchestrator
from mt5_feed import MT5Feed, SYM_CFG

WS_PORT = int(os.environ.get("WS_PORT", 8766))
SYMBOL = os.environ.get("SYMBOL", "XAUUSD")

feed = MT5Feed(symbol=SYMBOL)
sym_cfg = SYM_CFG.get(SYMBOL, {"step": 0.0001, "delta_th": 50})

orchestrator = AnalystOrchestrator(
    config={
        "imbalance": {"price_step": sym_cfg["step"], "imbalance_ratio": 3.0},
        "volume_profile": {"price_step": sym_cfg["step"]},
    },
    symbol=SYMBOL,
)

clients: Set = set()


async def handle_client(websocket, path=None):
    clients.add(websocket)
    print(f"🔗 Cliente conectado ({len(clients)})")
    await websocket.send(json.dumps({"type": "connected", "data": {"source": "mt5" if feed.connected else "simulation", "symbol": feed.symbol}}))
    await websocket.send(json.dumps({"type": "marker_types", "data": orchestrator.get_marker_types()}))
    await websocket.send(json.dumps({"type": "analyst_info", "data": orchestrator.get_analyst_info()}))
    await websocket.send(json.dumps({"type": "symbol_config", "data": SYM_CFG}))

    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                t = data.get("type", data.get("action", ""))

                if t == "marker":
                    analysis = orchestrator.analyze_marker(
                        marker_type=data.get("marker_type", "question"),
                        price=data.get("price", 0),
                        time_start=data.get("time_start", time.time() - 5),
                        time_end=data.get("time_end", time.time()),
                    )
                    await websocket.send(json.dumps({"type": "analysis", "data": analysis}, default=str))

                elif t == "switch_symbol":
                    sym = data.get("symbol", SYMBOL)
                    feed.switch_symbol(sym)
                    orchestrator.reset()
                    cfg = SYM_CFG.get(sym, {"step": 0.0001})
                    orchestrator.config["imbalance"] = {"price_step": cfg["step"], "imbalance_ratio": 3.0}
                    orchestrator.config["volume_profile"] = {"price_step": cfg["step"]}
                    await websocket.send(json.dumps({"type": "symbol_changed", "symbol": sym, "config": cfg}))

                elif t == "get_history":
                    hours = data.get("hours", 24)
                    sym = data.get("symbol", feed.symbol)
                    if sym != feed.symbol:
                        feed.switch_symbol(sym)
                    ticks = feed.get_history(hours)
                    for tk in ticks:
                        orchestrator.feed_tick(tk)
                    await websocket.send(json.dumps({"type": "history", "symbol": sym, "hours": hours, "count": len(ticks), "ticks": ticks[-50000:]}))

                elif t == "get_status":
                    await websocket.send(json.dumps({"type": "status", "data": orchestrator.get_realtime_status()}))

            except json.JSONDecodeError:
                pass
    except websockets.ConnectionClosed:
        pass
    finally:
        clients.discard(websocket)


async def broadcast_tick(tick_data: Dict):
    if not clients:
        return
    msg = json.dumps({"type": "tick", "data": tick_data})
    await asyncio.gather(*[c.send(msg) for c in clients], return_exceptions=True)


async def broadcast_status():
    while True:
        await asyncio.sleep(2)
        if clients:
            msg = json.dumps({"type": "engine_status", "data": orchestrator.get_realtime_status()})
            await asyncio.gather(*[c.send(msg) for c in clients], return_exceptions=True)


async def tick_processor():
    async for tick in feed.stream():
        orchestrator.feed_tick(tick)
        await broadcast_tick(tick)


async def main():
    print("=" * 60)
    print("🎯 MARKET ANALYST — MT5 Exness")
    print("=" * 60)
    print(f"📡 ws://localhost:{WS_PORT}")
    print(f"💱 {SYMBOL} | step={sym_cfg.get('step')} | delta_th={sym_cfg.get('delta_th')}")
    print(f"🔬 {list(orchestrator.analysts.keys())}")
    print("=" * 60)
    await websockets.serve(handle_client, "0.0.0.0", WS_PORT)
    await asyncio.gather(tick_processor(), broadcast_status())


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        feed.shutdown()
