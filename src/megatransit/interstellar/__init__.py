"""2225 星际 TOD 巨构概念：参数化的运力、时间、能源与安全校核。"""

from .model import ConceptParams, ConceptResult, evaluate
from .page import render as render_page

__all__ = ["ConceptParams", "ConceptResult", "evaluate", "render_page"]
