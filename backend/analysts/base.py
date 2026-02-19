"""
Base Analyst — Classe base para todos os analistas.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class AnalysisResult:
    analyst_name: str
    timestamp: float
    price: float
    classification: str
    confidence: float
    details: Dict[str, Any] = field(default_factory=dict)
    description: str = ""


class BaseAnalyst(ABC):
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.name = self.__class__.__name__
        self.tick_buffer: List[Dict] = []
        self.buffer_size = self.config.get("buffer_size", 500)
        self.is_ready = False

    def feed_tick(self, tick: Dict[str, Any]):
        self.tick_buffer.append(tick)
        if len(self.tick_buffer) > self.buffer_size:
            self.tick_buffer.pop(0)
        self._on_tick(tick)

    @abstractmethod
    def _on_tick(self, tick: Dict[str, Any]):
        pass

    @abstractmethod
    def analyze_region(self, price: float, time_start: float, time_end: float) -> AnalysisResult:
        pass

    @abstractmethod
    def get_realtime_status(self) -> Dict[str, Any]:
        pass

    def get_ticks_in_range(self, time_start: float, time_end: float) -> List[Dict]:
        return [t for t in self.tick_buffer if time_start <= t.get("timestamp", 0) <= time_end]

    def reset(self):
        self.tick_buffer.clear()
        self.is_ready = False
