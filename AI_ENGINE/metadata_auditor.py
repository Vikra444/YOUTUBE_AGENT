"""
V9 TITAN OMEGA CORE: FORENSIC REPUTATION FIREWALL
"Protecting the Empire's Voice with Neural Vigilance."
"""
import os
import json
import logging
import re
from difflib import SequenceMatcher
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

# Titan Framework Bridges
from AI_ENGINE.ai_client import client as ai
from AI_ENGINE.core_utils import TitanUtils, create_titan_logger

class MetadataAuditor:
    def __init__(self, channel_id: str):
        self.channel_id = channel_id
        self.logger = create_titan_logger(f"AUDITOR_V9_OMEGA_{channel_id}")
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # Memory Paths
        self.history_p = os.path.join(self.base_dir, "MEMORY", f"compliance_history_{channel_id}.json")
        self.status_p = os.path.join(self.base_dir, "MEMORY", f"audit_status_{channel_id}.json")
        self.title_history_p = os.path.join(self.base_dir, "MEMORY", f"title_history_{channel_id}.json")
        
        # Local Safety Data
        self.toxicity_patterns = [
            r"\b(kill|blood|death|murder|suicide|madarchod|behenchod|bc|mc|loot|fraud|scam)\b",
            r"\b(free money|earn daily|guaranteed|hack|unlimited cash)\b"
        ]
        self.clickbait_traps = ["WATCH NOW", "!!!", "BEFORE DELETED", "NO ONE KNOWS", "SHOCKING TRUTH"]

    def normalize_text(self, text: str) -> str:
        """Surgical text normalization for compliance auditing."""
        text = text.lower()
        text = re.sub(r'[^\w\s]', '', text)
        return " ".join(text.split())

    def _check_similarity(self, title: str) -> float:
        """Fuzzy Duplicate Detection: Sequence Matcher + Token Sort Ratio logic."""
        norm_title = self.normalize_text(title)
        history = TitanUtils.safe_load_json(self.title_history_p, [])
        max_score = 0
        
        for entry in history[-200:]:
            old_title = self.normalize_text(entry.get('text', ''))
            # Fuzzy match ratio
            ratio = SequenceMatcher(None, norm_title, old_title).ratio() * 100
            max_score = max(max_score, ratio)
            if max_score > 85: break
            
        return max_score

    def _local_policy_scan(self, metadata: Dict) -> Dict:
        """Rapid local scan for toxicity and clickbait."""
        title = metadata.get('title', '')
        desc = metadata.get('description', '')
        text_blob = (title + " " + desc).lower()
        
        issues = []
        risk_score = 0
        
        for pattern in self.toxicity_patterns:
            if re.search(pattern, text_blob):
                issues.append("TOXIC_LANGUAGE_DETECTED")
                risk_score += 40
                
        for trap in self.clickbait_traps:
            if trap.lower() in text_blob:
                issues.append(f"CLICKBAIT_TRAP_{trap}")
                risk_score += 15
                
        return {"issues": issues, "local_risk": min(100, risk_score)}

    def _calculate_risk(self, local_risk: int, ai_risk: int, sim_score: float) -> int:
        """Hybrid Risk Matrix Calculation."""
        base_risk = max(local_risk, ai_risk)
        if sim_score > 85: base_risk = max(base_risk, 80)
        elif sim_score > 70: base_risk = max(base_risk, 50)
        return min(100, base_risk)

    def _ai_audit(self, metadata: Dict, niche: str) -> Dict:
        """Deep Neural Audit for subtle policy nuances."""
        prompt = f"""
        ACT AS A FORENSIC YOUTUBE COMPLIANCE EXPERT.
        NICHE: {niche}
        METADATA: {json.dumps(metadata)}
        
        AUDIT FOR:
        1. Clickbait Intensity (Misleading Traps).
        2. Policy Violations (Community Guidelines).
        3. Monetization Suitability (Yellow Dollar Risk).
        4. Provide REPAIRED_METADATA if severity > PASS.
        
        RETURN JSON:
        {{
            "severity": "PASS/WARN/AUTOFIX/BLOCK",
            "policy_issues": [],
            "monetization_risk": 0,
            "ctr_quality": 0,
            "repaired_metadata": {{}}
        }}
        """
        try:
            raw = ai.generate_content(prompt, system="Compliance Shield V9 Active.")
            return json.loads(TitanUtils.sanitize_content(raw))
        except:
            return {"severity": "AUTOFIX", "monetization_risk": 30, "policy_issues": ["AI_TIMEOUT_FALLBACK"]}

    def audit_metadata(self, metadata: Dict, niche: str = "General") -> Dict:
        """The Master Audit Pipeline: Forensic Integrity Check."""
        self.logger.info(f"AUDITING | Niche: {niche} | Title: {metadata.get('title', '')[:30]}...")
        
        # 1. Similarity Check
        sim_score = self._check_similarity(metadata.get('title', ''))
        
        # 2. Local Safety Scan
        local_audit = self._local_policy_scan(metadata)
        
        # 3. AI Deep Scan
        ai_audit = self._ai_audit(metadata, niche)
        
        # 4. Final Risk Consolidation
        final_risk = self._calculate_risk(local_audit['local_risk'], ai_audit['monetization_risk'], sim_score)
        
        # Reputation Adjustment
        reputation = self._get_reputation_penalty()
        final_risk = min(100, final_risk + reputation)
        
        severity = ai_audit['severity']
        if final_risk > 75: severity = "BLOCK"
        elif final_risk > 50: severity = "AUTOFIX"
        
        report = {
            "channel_id": self.channel_id,
            "severity": severity,
            "duplicate_score": round(sim_score, 2),
            "monetization_risk": final_risk,
            "ctr_quality": ai_audit.get('ctr_quality', 70),
            "repaired_metadata": ai_audit.get('repaired_metadata', metadata),
            "niche": niche,
            "timestamp": datetime.now().isoformat()
        }
        
        self._log_compliance(report)
        self._write_status(report)
        
        log_msg = f"AUDIT {severity} | Risk: {final_risk} | Similarity: {sim_score:.1f}%"
        self.logger.info(log_msg)
        
        return report

    def repair_metadata(self, metadata: Dict, niche: str = "General") -> Dict:
        """Surgically repairs metadata if audit returns WARN or BLOCK."""
        report = self.audit_metadata(metadata, niche)
        if report['severity'] == "PASS": return metadata
        
        self.logger.warning(f"REPAIRING METADATA | Severity: {report['severity']}")
        return report['repaired_metadata']

    def _get_reputation_penalty(self) -> int:
        """Tracks past risky behavior to increase strictness."""
        history = TitanUtils.safe_load_json(self.history_p, [])
        risky_count = len([h for h in history[-20:] if h.get('monetization_risk', 0) > 50])
        return risky_count * 2 # Penalty points

    def _log_compliance(self, report: Dict):
        history = TitanUtils.safe_load_json(self.history_p, [])
        history.append(report)
        TitanUtils.safe_save_json(self.history_p, history[-500:])

    def _write_status(self, report: Dict):
        TitanUtils.safe_save_json(self.status_p, report)

    def check_safe(self, title: str) -> bool:
        """Backward compatibility bridge for simple safety check."""
        report = self.audit_metadata({"title": title, "description": ""})
        return report['severity'] != "BLOCK"
