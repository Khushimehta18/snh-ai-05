"""Assemble the decision input and, when the config asks for it, attach the findings of the deterministic detectors.

Kept apart from inputs.py because the detectors import the input type. The result is still pure data: decide() does
the rest without a database.
"""
import sqlite3
from datetime import date

from backend.app.decision.inputs import DecisionInput, assemble
from backend.app.findings.detect import detect_all
from backend.app.policy.config import PolicyConfig


def attach_findings(data: DecisionInput, config: PolicyConfig) -> DecisionInput:
    if config.income_tolerance is None or config.max_document_age_days is None:
        return data
    findings = detect_all(data, config.income_tolerance, config.max_document_age_days)
    return data.model_copy(update={"findings": tuple(findings)})


def prepare_input(db: sqlite3.Connection, application_id: int, config: PolicyConfig, as_of: date) -> DecisionInput:
    return attach_findings(assemble(db, application_id, config, as_of), config)
