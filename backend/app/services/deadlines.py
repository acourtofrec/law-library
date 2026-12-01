"""Deadline check: the user enters the date; if a rule in the library sets an
earlier date, the user is told the time requirement that applies (2026-11-29).
Court-day rules are only flagged (holidays vary by court); the user is told to
confirm with the clerk."""
from datetime import date, timedelta

from app.models.library import DeadlineRule


def rule_due_date(rule: DeadlineRule, trigger: date) -> date | None:
    if rule.day_type == "calendar":
        return trigger + timedelta(days=rule.days)
    return None


def check(rule: DeadlineRule | None, trigger: date | None, user_due: date) -> tuple[bool, str | None]:
    if rule is None or trigger is None:
        return False, None
    due = rule_due_date(rule, trigger)
    if due is None:
        return False, (f"{rule.rule_citation}: {rule.days} court days from {rule.trigger_event}. "
                       "Court days skip weekends and court holidays; confirm the date with the clerk.")
    if user_due > due:
        return True, (f"Your date ({user_due.isoformat()}) is later than the time the rule allows. "
                      f"{rule.rule_citation} sets {rule.days} days from {rule.trigger_event}, "
                      f"which is {due.isoformat()}. Confirm the date with the clerk.")
    return False, None
