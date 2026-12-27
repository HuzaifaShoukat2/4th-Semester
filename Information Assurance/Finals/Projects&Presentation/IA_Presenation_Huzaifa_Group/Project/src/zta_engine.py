"""Core Policy Decision Point (PDP) engine for Zero Trust & Microsegmentation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ZeroTrustEngine:
    """Evaluates access requests against NIST SP 800-207 Zero Trust policies.

    Acts as the Policy Decision Point (PDP) that inspects user identity/role,
    source and target network zones, device posture (health score), and
    requested protocol/port before instructing the Policy Enforcement Point (PEP).
    """

    def __init__(self, policy_path: str | Path | None = None) -> None:
        if policy_path is None:
            policy_path = Path(__file__).resolve().parent.parent / "config" / "policies.json"
        self.policy_path = Path(policy_path)
        self.policies = self._load_policies()
        self.audit_log: list[dict[str, Any]] = []

    def _load_policies(self) -> dict[str, Any]:
        """Load microsegmentation and posture policies from JSON configuration."""
        if not self.policy_path.exists():
            raise FileNotFoundError(f"Policy configuration not found at: {self.policy_path}")
        with self.policy_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    @property
    def user_roles(self) -> list[str]:
        return list(self.policies.get("user_roles", []))

    @property
    def network_zones(self) -> dict[str, dict[str, Any]]:
        return dict(self.policies.get("network_zones", {}))

    @property
    def protocols(self) -> dict[str, dict[str, Any]]:
        return dict(self.policies.get("protocols", {}))

    @property
    def target_policies(self) -> dict[str, dict[str, Any]]:
        return dict(self.policies.get("target_policies", {}))

    def _is_internal_zone(self, zone_name: str) -> bool:
        """Return True if the given network zone is an internal corporate asset."""
        zone_info = self.network_zones.get(zone_name, {})
        return bool(zone_info.get("is_internal", False))

    def _build_decision(
        self,
        *,
        status: str,
        reason: str,
        enforcement_action: str,
        rule_triggered: str,
        nist_reference: str,
        user_role: str,
        source_zone: str,
        target_zone: str,
        device_health_score: int,
        protocol: str,
    ) -> dict[str, Any]:
        """Construct a standardized PDP decision dictionary and append to audit log."""
        timestamp = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = {
            "Timestamp": timestamp,
            "User Role": user_role,
            "Source Zone": source_zone,
            "Target Zone": target_zone,
            "Health Score": device_health_score,
            "Protocol/Port": protocol,
            "Status": status,
            "Rule Triggered": rule_triggered,
            "Enforcement Action": enforcement_action,
            "Reason": reason,
        }
        self.audit_log.insert(0, log_entry)

        return {
            "Status": status,
            "Reason": reason,
            "Enforcement_Action": enforcement_action,
            "Rule_Triggered": rule_triggered,
            "NIST_Reference": nist_reference,
            "Timestamp": timestamp,
            "Log_Entry": log_entry,
        }

    def evaluate_request(
        self,
        user_role: str,
        source_zone: str,
        target_zone: str,
        device_health_score: int | float,
        protocol: str,
    ) -> dict[str, Any]:
        """Evaluate an access request and return a structured Zero Trust decision."""
        try:
            health_score = int(device_health_score)
        except (TypeError, ValueError):
            health_score = 0

        health_score = max(0, min(100, health_score))

        # 1. Input validation against known policy entities
        if user_role not in self.user_roles:
            return self._build_decision(
                status="DENY",
                reason=f"Unrecognized user role '{user_role}'. Explicit identity verification failed.",
                enforcement_action="Blocked at PEP (Invalid Identity)",
                rule_triggered="Identity Verification Rule",
                nist_reference="NIST SP 800-207 Tenet 3 (Per-Session Authentication)",
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        if source_zone not in self.network_zones or target_zone not in self.network_zones:
            return self._build_decision(
                status="DENY",
                reason="Source or target network zone is not registered in microsegmentation policy.",
                enforcement_action="Dropped at PEP (Unknown Zone)",
                rule_triggered="Zone Registry Check",
                nist_reference="NIST SP 800-207 Tenet 1 (All Resources Inventory)",
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        target_is_internal = self._is_internal_zone(target_zone)
        untrusted_sources = self.policies.get("isolation_rules", {}).get(
            "untrusted_source_zones", ["Guest Wi-Fi"]
        )

        # 2. Isolation Rule: Guest Wi-Fi -> Any Internal Zone is immediately denied
        if source_zone in untrusted_sources and target_is_internal:
            return self._build_decision(
                status="DENY",
                reason=(
                    f"Isolation Rule Violation: Traffic from untrusted source '{source_zone}' "
                    f"to internal zone '{target_zone}' is strictly prohibited."
                ),
                enforcement_action="Quarantined via PEP (Guest Isolation Enforced)",
                rule_triggered="Isolation Rule",
                nist_reference="NIST SP 800-207 Tenet 2 (No Implicit Trust from Network Location)",
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        # 3. Guest User Role Restriction on Internal Resources
        if user_role == "Guest User" and target_is_internal:
            return self._build_decision(
                status="DENY",
                reason=(
                    f"Least Privilege Violation: 'Guest User' is not authorized to access "
                    f"internal resource '{target_zone}'."
                ),
                enforcement_action="Blocked at PEP (Unprivileged Role)",
                rule_triggered="Guest Role Restriction",
                nist_reference="NIST SP 800-207 Tenet 4 (Least Privilege Access)",
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        # 4. Target Policy Lookup (covers Database Cluster, Domain Controller, Internal Servers, Subnets)
        policy = self.target_policies.get(target_zone)
        if not policy:
            return self._build_decision(
                status="DENY",
                reason=(
                    f"Default Deny: No explicit allow policy exists for target zone '{target_zone}'."
                ),
                enforcement_action="Dropped at PEP (Implicit Deny)",
                rule_triggered="Default Deny Baseline",
                nist_reference="NIST SP 800-207 (Zero Trust Default Deny)",
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        rule_name = policy.get("rule_name", "Microsegmentation Policy")
        nist_ref = policy.get("nist_reference", "NIST SP 800-207")
        allowed_roles = policy.get("allowed_roles", [])
        min_health = int(policy.get("min_health_score", 80))
        allowed_protocols = policy.get("allowed_protocols", [])

        # Check Role Authorization
        if user_role not in allowed_roles:
            allowed_str = ", ".join(allowed_roles)
            return self._build_decision(
                status="DENY",
                reason=(
                    f"{rule_name} Violation: Role '{user_role}' is not authorized for "
                    f"'{target_zone}'. Allowed role(s): {allowed_str}."
                ),
                enforcement_action="Blocked at PEP (Unauthorized Role)",
                rule_triggered=rule_name,
                nist_reference=nist_ref,
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        # Check Device Health Score (Posture Assessment)
        if health_score < min_health:
            return self._build_decision(
                status="DENY",
                reason=(
                    f"{rule_name} Violation: Device Health Score ({health_score}/100) is below "
                    f"the minimum required threshold ({min_health}/100) for '{target_zone}'."
                ),
                enforcement_action="Quarantined via PEP (Device Posture Non-Compliant)",
                rule_triggered=rule_name,
                nist_reference=nist_ref,
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        # Check Protocol / Port Encryption & Microsegmentation Policy
        proto_meta = self.protocols.get(protocol, {})
        if not proto_meta.get("encrypted", False):
            return self._build_decision(
                status="DENY",
                reason=(
                    f"Transport Security Violation: Unencrypted protocol '{protocol}' is "
                    f"blocked for '{target_zone}'. Encrypted transport is mandatory."
                ),
                enforcement_action="Dropped at PEP (Insecure Protocol Blocked)",
                rule_triggered="Encrypted Transport Rule",
                nist_reference="NIST SP 800-207 Tenet 2 (Secure All Communication)",
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        if allowed_protocols and protocol not in allowed_protocols:
            allowed_proto_str = ", ".join(allowed_protocols)
            return self._build_decision(
                status="DENY",
                reason=(
                    f"{rule_name} Violation: Protocol '{protocol}' is not permitted for "
                    f"'{target_zone}'. Permitted: {allowed_proto_str}."
                ),
                enforcement_action="Dropped at PEP (Port/Protocol Filtered)",
                rule_triggered=rule_name,
                nist_reference=nist_ref,
                user_role=user_role,
                source_zone=source_zone,
                target_zone=target_zone,
                device_health_score=health_score,
                protocol=protocol,
            )

        # 5. All Zero Trust checks passed -> ALLOW
        return self._build_decision(
            status="ALLOW",
            reason=(
                f"{rule_name} Satisfied: '{user_role}' from '{source_zone}' verified with "
                f"Device Health Score {health_score}/100 (min {min_health}) over {protocol}."
            ),
            enforcement_action="mTLS Encrypted Tunnel Established via PEP",
            rule_triggered=rule_name,
            nist_reference=nist_ref,
            user_role=user_role,
            source_zone=source_zone,
            target_zone=target_zone,
            device_health_score=health_score,
            protocol=protocol,
        )
