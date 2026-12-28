"""Starter questions per workspace profile (mirrors the main app)."""
STARTERS = {
    "workforce": [
        "Which critical access requests are still pending?",
        "Which teams have the most unresolved employee cases?",
        "Propose approving payroll access request AR-000001, row ID 1.",
        "Which employees are waiting for equipment?",
    ],
    "client_ops": [
        "Which critical incidents have no owner?",
        "How is Harborline Logistics performing against its service targets?",
        "Which managed assets have overdue patches?",
        "Which clients have the most open tickets?",
    ],
}
GENERAL = [
    "What tables are available in this workspace?",
    "Which records need my attention?",
    "Summarize recent activity.",
    "Which issues should I investigate first?",
]


def for_profile(profile: str | None) -> list[str]:
    return STARTERS.get(profile or "", GENERAL)
