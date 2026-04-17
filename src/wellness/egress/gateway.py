from __future__ import annotations

import json
from hashlib import sha256
from typing import Any

try:  # pragma: no cover - dependency availability is environment-specific
    from anthropic import Anthropic
except ImportError:  # pragma: no cover
    Anthropic = None

from wellness.config import Settings
from wellness.db.repos.audit import append_audit_entry
from wellness.domain.models import GoalReportPayload
from wellness.egress.minimizer import minimize_for_egress
from wellness.egress.prompts import GOAL_ANALYSIS_SYSTEM_PROMPT


class EgressGateway:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send_goal_report(
        self,
        connection: Any,
        *,
        actor_chat_id: int,
        report: GoalReportPayload,
    ) -> str:
        payload = minimize_for_egress(report)
        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        payload_bytes = serialized.encode("utf-8")

        if len(payload_bytes) > self.settings.max_egress_payload_bytes:
            append_audit_entry(
                connection,
                action="egress.goal_report",
                target="anthropic",
                outcome="error",
                actor_chat_id=actor_chat_id,
                detail=json.dumps({"reason": "payload_too_large", "bytes": len(payload_bytes)}),
            )
            raise ValueError("Goal report payload exceeds the configured egress size limit")

        payload_hash = sha256(payload_bytes).hexdigest()

        if Anthropic is None:
            append_audit_entry(
                connection,
                action="egress.goal_report",
                target="anthropic",
                outcome="error",
                actor_chat_id=actor_chat_id,
                detail=json.dumps({"reason": "anthropic_missing", "sha256": payload_hash}),
            )
            raise RuntimeError("anthropic dependency is not installed")

        if not self.settings.anthropic_api_key:
            append_audit_entry(
                connection,
                action="egress.goal_report",
                target="anthropic",
                outcome="error",
                actor_chat_id=actor_chat_id,
                detail=json.dumps({"reason": "api_key_missing", "sha256": payload_hash}),
            )
            raise RuntimeError("ANTHROPIC_API_KEY is not configured")

        client = Anthropic(api_key=self.settings.anthropic_api_key)
        response = client.messages.create(
            model=self.settings.anthropic_model,
            max_tokens=800,
            system=GOAL_ANALYSIS_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": serialized}],
        )

        append_audit_entry(
            connection,
            action="egress.goal_report",
            target="anthropic",
            outcome="ok",
            actor_chat_id=actor_chat_id,
            detail=json.dumps({"sha256": payload_hash, "bytes": len(payload_bytes)}),
        )

        return "\n".join(
            block.text
            for block in response.content
            if getattr(block, "type", None) == "text" and getattr(block, "text", None)
        ).strip()
