"""Source reliability as configuration. Values are a PROPOSAL by the project (judgment), not measured.

They exist so evidence carries a reliability and the reason for it; revisit with real data. The basis text is
stored with every source row, so a later change creates a new source row and old evidence keeps its old basis.
"""
from backend.app.evidence.models import NewSource

PROPOSAL = "Project proposal (judgment, not measured). "

_TABLE: dict[str, tuple[float, str]] = {
    "payslip": (0.7, PROPOSAL + "Issued by the employer; the applicant may supply an altered or overstated one."),
    "bank_statement": (0.9, PROPOSAL + "Issued by a bank and harder for the applicant to alter."),
    "id_document": (0.9, PROPOSAL + "Issued by an authority; says nothing about income."),
}
_DEFAULT = (0.5, PROPOSAL + "Unknown source type, neutral value.")


def source_for(name: str, source_type: str) -> NewSource:
    reliability, basis = _TABLE.get(source_type, _DEFAULT)
    return NewSource(name=name, source_type=source_type, reliability=reliability, reliability_basis=basis)
