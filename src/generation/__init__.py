"""Module de génération des réponses (membre 3)."""

from src.generation.fake import FakeGenerator
from src.generation.generator import HFGenerator, load_generator

__all__ = ["FakeGenerator", "HFGenerator", "load_generator"]
