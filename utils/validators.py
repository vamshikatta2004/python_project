"""Input validation helpers to keep user inputs clean and safe."""

from __future__ import annotations

import re


def clean_text(value: str | None, max_length: int = 2000) -> str:
    """Strip whitespace and cap excessively long text inputs."""
    if not value:
        return ""
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned[:max_length]


def validate_company_and_role(company: str, role: str) -> tuple[bool, str]:
    """Validate company name and job role inputs."""
    c = clean_text(company, 100)
    r = clean_text(role, 100)
    if len(c) < 2:
        return False, "Please enter a valid company name (at least 2 characters)."
    if len(r) < 2:
        return False, "Please enter a valid job role (at least 2 characters)."
    return True, ""


def validate_answer(answer: str, min_words: int = 3) -> tuple[bool, str]:
    """Ensure the candidate typed a meaningful answer before evaluation."""
    text = (answer or "").strip()
    if not text:
        return False, "Please enter your answer before submitting."
    words = text.split()
    if len(words) < min_words:
        return False, f"Please write at least {min_words} words so we can evaluate your response meaningfully."
    return True, ""


def validate_salary_inputs(current_lpa: float, expected_lpa: float) -> tuple[bool, str]:
    """Validate salary figures in LPA (Lakhs Per Annum)."""
    if current_lpa < 0:
        return False, "Current salary cannot be negative."
    if expected_lpa <= 0:
        return False, "Expected salary must be greater than 0 LPA."
    if expected_lpa > 500:
        return False, "Please enter a realistic salary figure in LPA (e.g., 6.5 or 18.0)."
    if current_lpa > 0 and expected_lpa < current_lpa * 0.5:
        return False, "Expected salary looks unusually low compared to current salary. Please double-check."
    return True, ""
