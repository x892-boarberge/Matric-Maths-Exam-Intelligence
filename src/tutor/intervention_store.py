"""Intervention + outcome store.

The measurement layer of the Tutor Learning Engine.

When the tutor takes a corrective action (shows a memo line, routes to a
prerequisite, offers a worked example), that action is logged as an
intervention. When the learner demonstrates improvement later, that is
logged as an outcome.

The fourth question -- "did that teaching actually work?" -- is
answered by looking at the outcome table.

Design principles (from docs/spirit.md):
  - Every corrective action is measured, not assumed.
  - Transfer matters more than immediate performance.
  - Outcomes feed back into discoveries as signals.
"""
from __future__ import annotations

import json
import hashlib
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _days_between(iso_a: str, iso_b: str) -> Optional[int]:
    try:
        a = datetime.fromisoformat(iso_a)
        b = datetime.fromisoformat(iso_b)
        return abs((b - a).days)
    except Exception:
        return None


ACTION_TYPES = (
    "memo_line_shown",       # tutor showed the memo's version of a missed step
    "prerequisite_drill",    # tutor routed to a foundational drill
    "worked_example",        # tutor showed a sibling / worked example
    "hint",                  # tutor gave a specific hint
    "teacher_referred",      # discovery referred to teacher dashboard
)

RESULT_VALUES = ("improved", "unchanged", "worsened", "unknown")


class InterventionStore:
    """Log interventions and outcomes against the same sqlite connection."""

    def __init__(self, conn, lock=None):
        self.conn = conn
        self._lock = lock or threading.RLock()

    @staticmethod
    def _has_real_learner_provenance(context_json: Optional[str]) -> bool:
        try:
            context = json.loads(context_json or "{}")
        except (TypeError, ValueError):
            return False
        return (
            isinstance(context, dict)
            and context.get("source_provenance") == "real_learner"
        )

    @staticmethod
    def content_version(content) -> str:
        """Fingerprint the exact authored content passed to a learner."""
        encoded = json.dumps(
            content, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return "sha256:" + hashlib.sha256(encoded).hexdigest()

    def record_delivered_intervention(
        self,
        attempt_id: str,
        delivery_key: str,
        action_type: str,
        action_desc: str,
        version: str,
        *,
        assistance: Optional[dict] = None,
        post_teaching_assessment: Optional[dict] = None,
        details: Optional[dict] = None,
    ) -> str:
        """Record an intervention after the caller has actually delivered it.

        The persisted attempt is the authority for learner, question, skill,
        session, and data provenance. A deterministic primary key makes a
        retry idempotent; reusing a delivery key with different facts fails.
        Callers must invoke this only after the display/delivery operation has
        completed. No learner answer or free-text response belongs in context.
        """
        for field_name, value in (
            ("attempt_id", attempt_id),
            ("delivery_key", delivery_key),
            ("action_desc", action_desc),
            ("version", version),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        if action_type not in ACTION_TYPES:
            raise ValueError("invalid action_type: " + str(action_type))
        if assistance is not None and not isinstance(assistance, dict):
            raise TypeError("assistance must be a dictionary or None")
        if details is not None and not isinstance(details, dict):
            raise TypeError("details must be a dictionary or None")
        if post_teaching_assessment is not None:
            if not isinstance(post_teaching_assessment, dict):
                raise TypeError("post_teaching_assessment must be a dictionary")
            allowed_assessment_fields = {
                "kind", "available", "correct", "score", "max_score",
            }
            if set(post_teaching_assessment) - allowed_assessment_fields:
                raise ValueError("post-teaching assessment contains unsupported fields")
            if any(
                not isinstance(value, (str, bool, int, float)) and value is not None
                for value in post_teaching_assessment.values()
            ):
                raise TypeError("post-teaching assessment values must be scalar")

        intervention_id = "inv_" + hashlib.sha256(
            (attempt_id + "\0" + delivery_key).encode("utf-8")
        ).hexdigest()
        context = dict(details or {})
        context.update({
            "evidence_kind": "delivered_learning_intervention",
            "attempt_id": attempt_id,
            "version": version,
            "assistance": dict(assistance or {}),
            "post_teaching_assessment": post_teaching_assessment,
        })
        context_json = json.dumps(
            context, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )

        with self._lock:
            if self.conn.in_transaction:
                raise RuntimeError(
                    "cannot record an intervention inside another transaction"
                )
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                attempt_cursor = self.conn.execute(
                    "SELECT learner_id, skill_id, question_id, session_id, "
                    "evidence_json, hint_level FROM attempt WHERE attempt_id = ?",
                    (attempt_id,),
                )
                attempt_row = attempt_cursor.fetchone()
                if attempt_row is None:
                    raise ValueError("no such persisted attempt")
                attempt = dict(zip(
                    [description[0] for description in attempt_cursor.description],
                    attempt_row,
                ))
                try:
                    evidence = json.loads(attempt["evidence_json"] or "{}")
                    provenance = evidence.get("_methodmarker", {}).get(
                        "source_provenance", "unknown"
                    )
                except (TypeError, ValueError, AttributeError):
                    provenance = "unknown"
                from .learner_store import LEARNING_PROVENANCE
                if (not isinstance(provenance, str)
                        or provenance not in LEARNING_PROVENANCE):
                    provenance = "unknown"
                context["source_provenance"] = provenance
                context["assistance"].setdefault(
                    "observed_hint_level", attempt["hint_level"]
                )
                context_json = json.dumps(
                    context, ensure_ascii=False, sort_keys=True,
                    separators=(",", ":"),
                )

                expected = (
                    attempt["learner_id"], None, attempt["skill_id"],
                    attempt["question_id"], action_type, action_desc,
                    attempt["session_id"], context_json,
                )
                existing = self.conn.execute(
                    "SELECT learner_id, discovery_id, skill_id, question_id, "
                    "action_type, action_desc, session_id, context "
                    "FROM intervention WHERE intervention_id = ?",
                    (intervention_id,),
                ).fetchone()
                if existing is not None:
                    if tuple(existing) != expected:
                        raise ValueError(
                            "delivery key already records different intervention evidence"
                        )
                    self.conn.rollback()
                    return intervention_id

                self.conn.execute(
                    "INSERT INTO intervention "
                    "(intervention_id, learner_id, discovery_id, skill_id, "
                    "question_id, action_type, action_desc, applied_at, "
                    "session_id, context) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        intervention_id, attempt["learner_id"], None,
                        attempt["skill_id"], attempt["question_id"], action_type,
                        action_desc, _now(), attempt["session_id"], context_json,
                    ),
                )
                self.conn.commit()
            except BaseException:
                if self.conn.in_transaction:
                    self.conn.rollback()
                raise
        return intervention_id

    # ------------------------------------------------------------------
    # Interventions
    # ------------------------------------------------------------------

    def log(
        self,
        learner_id: str,
        skill_id: str,
        action_type: str,
        action_desc: str,
        discovery_id: Optional[str] = None,
        question_id: Optional[str] = None,
        session_id: Optional[str] = None,
        context: Optional[dict] = None,
    ) -> str:
        if action_type not in ACTION_TYPES:
            raise ValueError("invalid action_type: " + action_type)
        inv_id = "inv_" + uuid.uuid4().hex[:12]
        self.conn.execute(
            "INSERT INTO intervention "
            "(intervention_id, learner_id, discovery_id, skill_id, question_id, "
            " action_type, action_desc, applied_at, session_id, context) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                inv_id, learner_id, discovery_id, skill_id, question_id,
                action_type, action_desc, _now(), session_id,
                json.dumps(context or {}),
            ),
        )
        self.conn.commit()
        return inv_id

    def get(self, intervention_id: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT * FROM intervention WHERE intervention_id = ?",
            (intervention_id,),
        ).fetchone()
        return dict(row) if row else None

    def list_open(self, learner_id: str, skill_id: str) -> list[dict]:
        """Interventions on this learner + skill with no outcome recorded yet."""
        rows = self.conn.execute(
            "SELECT i.* FROM intervention i "
            "LEFT JOIN outcome o ON o.intervention_id = i.intervention_id "
            "WHERE i.learner_id = ? AND i.skill_id = ? AND o.outcome_id IS NULL "
            "ORDER BY i.applied_at DESC",
            (learner_id, skill_id),
        ).fetchall()
        return [dict(r) for r in rows]

    def list_recent(self, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM intervention ORDER BY applied_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Outcomes
    # ------------------------------------------------------------------

    def record_outcome(
        self,
        intervention_id: str,
        learner_id: str,
        result: str,
        measurement_kind: str = "transfer",
        evidence: Optional[dict] = None,
    ) -> str:
        if result not in RESULT_VALUES:
            raise ValueError("invalid result: " + result)
        inv = self.get(intervention_id)
        if not inv:
            raise ValueError("no such intervention: " + intervention_id)
        days = _days_between(inv["applied_at"], _now())
        out_id = "out_" + uuid.uuid4().hex[:12]
        self.conn.execute(
            "INSERT INTO outcome "
            "(outcome_id, intervention_id, learner_id, measured_at, "
            " measurement_kind, result, days_since, evidence) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                out_id, intervention_id, learner_id, _now(),
                measurement_kind, result, days,
                json.dumps(evidence or {}),
            ),
        )
        self.conn.commit()

        # Feed back into the discovery as a signal
        if (inv.get("discovery_id")
                and self._has_real_learner_provenance(inv.get("context"))):
            self._update_discovery_signal(
                inv["discovery_id"], result, inv["action_type"]
            )
        return out_id

    def _update_discovery_signal(
        self, discovery_id: str, result: str, action_type: str
    ) -> None:
        """Reflect the outcome back into the discovery's evidence signals."""
        try:
            row = self.conn.execute(
                "SELECT evidence_signals FROM tutor_discovery WHERE discovery_id = ?",
                (discovery_id,),
            ).fetchone()
            if not row:
                return
            try:
                signals = json.loads(row["evidence_signals"] or "{}")
            except Exception:
                signals = {}
            # Aggregate: any successful intervention proves it can be fixed
            history = signals.get("intervention_history", [])
            history.append({
                "action": action_type,
                "result": result,
                "at": _now(),
                "source_provenance": "real_learner",
            })
            signals["intervention_history"] = history[-20:]  # cap
            real_history = [
                item for item in signals["intervention_history"]
                if isinstance(item, dict)
                and item.get("source_provenance") == "real_learner"
            ]
            if any(item.get("result") == "improved" for item in real_history):
                signals["successful_intervention"] = True
                signals["successful_intervention_provenance"] = "real_learner"
            elif any(item.get("result") == "worsened" for item in real_history):
                signals["successful_intervention"] = False
                signals["successful_intervention_provenance"] = "real_learner"
            else:
                # A legacy success flag without provenance is not evidence.
                signals["successful_intervention"] = None
                signals["successful_intervention_provenance"] = "real_learner"
            self.conn.execute(
                "UPDATE tutor_discovery SET evidence_signals = ?, "
                "  last_seen_at = ? WHERE discovery_id = ?",
                (json.dumps(signals), _now(), discovery_id),
            )
            self.conn.commit()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Effectiveness
    # ------------------------------------------------------------------

    def effectiveness(self, discovery_id: str) -> dict:
        """Across all interventions for a discovery: how often did it work?"""
        rows = self.conn.execute(
            "SELECT o.result, i.context FROM outcome o "
            "JOIN intervention i ON i.intervention_id = o.intervention_id "
            "WHERE i.discovery_id = ?",
            (discovery_id,),
        ).fetchall()
        counts = {}
        for row in rows:
            if not self._has_real_learner_provenance(row["context"]):
                continue
            counts[row["result"]] = counts.get(row["result"], 0) + 1
        total = sum(counts.values())
        improved = counts.get("improved", 0)
        return {
            "discovery_id": discovery_id,
            "available": total > 0,
            "total": total,
            "improved": improved,
            "unchanged": counts.get("unchanged", 0),
            "worsened": counts.get("worsened", 0),
            "rate": (improved / total) if total else None,
        }

    def summary(self) -> dict:
        interventions = self.conn.execute(
            "SELECT intervention_id, context FROM intervention"
        ).fetchall()
        real_ids = {
            row["intervention_id"] for row in interventions
            if self._has_real_learner_provenance(row["context"])
        }
        outcomes = self.conn.execute(
            "SELECT intervention_id, result FROM outcome"
        ).fetchall()
        real_outcomes = [row for row in outcomes if row["intervention_id"] in real_ids]
        total_inv = len(real_ids)
        total_out = len(real_outcomes)
        improved = sum(1 for row in real_outcomes if row["result"] == "improved")
        return {
            "interventions": total_inv,
            "outcomes": total_out,
            "improved": improved,
            "available": total_out > 0,
            "measured_rate": (improved / total_out) if total_out else None,
        }
