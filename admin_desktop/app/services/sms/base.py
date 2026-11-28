"""SMS Adapter interface and delivery result model."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SMSResult:
    success: bool
    adapter_name: str
    status: str
    detail: str = ""


class SMSAdapter(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def send(self, phone: str, message: str) -> SMSResult: ...
