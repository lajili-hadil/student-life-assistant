"""CLI wrapper for page-level evaluation; shared schemas are unchanged."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.evaluation.m4_eval import (  # noqa: E402
    evaluate,
    main,
    p95,
    readl,
    retrieval_metrics,
    validate_question,
)

__all__ = ["evaluate", "main", "p95", "readl", "retrieval_metrics", "validate_question"]

if __name__ == "__main__":
    main()
