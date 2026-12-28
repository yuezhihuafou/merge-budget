"""Offline analysis of additive resource budgets."""

from .model import parse_scenario
from .solver import analyze

__all__ = ["parse_scenario", "analyze"]
