from datetime import datetime
from typing import List, Dict, Optional
import uuid

from config import (
    TicketCategory,
    TicketPriority,
    ALERT_RULES
)
from models import Alert, AlertResolve


class AlertManager:
    def __init__(self):
        self.alert_rules = ALERT_RULES
        self.alerts: Dict[str, Alert] = {}

    def _generate_alert_id(self) -> str:
        return f"ALT-{uuid.uuid4().hex[:12].upper()}"

    def check_alert_conditions(
        self,
        category: Optional[TicketCategory],
        priority: TicketPriority
    ) -> List[Dict]:
        matched_alerts = []
        
        if category is None:
            return matched_alerts
        
        for alert_type, rule in self.alert_rules.items():
            category_match = category in rule["categories"]
            priority_match = priority in rule["priorities"]
            
            if category_match and priority_match:
                matched_alerts.append({
                    "alert_type": alert_type,
                    "description": rule["description"],
                    "matched_categories": [c.value for c in rule["categories"]],
                    "matched_priorities": [p.value for p in rule["priorities"]]
                })
        
        return matched_alerts

    def create_alert(
        self,
        ticket_id: str,
        alert_type: str,
        description: str
    ) -> Alert:
        alert_id = self._generate_alert_id()
        
        alert = Alert(
            alert_id=alert_id,
            ticket_id=ticket_id,
            alert_type=alert_type,
            description=description,
            created_at=datetime.now(),
            is_resolved=False,
            resolved_at=None
        )
        
        self.alerts[alert_id] = alert
        return alert

    def process_ticket_alerts(
        self,
        ticket_id: str,
        category: Optional[TicketCategory],
        priority: TicketPriority
    ) -> List[Alert]:
        created_alerts = []
        
        alert_conditions = self.check_alert_conditions(category, priority)
        
        for condition in alert_conditions:
            existing_alert = self.get_alert_by_ticket_and_type(ticket_id, condition["alert_type"])
            
            if existing_alert is None or existing_alert.is_resolved:
                alert = self.create_alert(
                    ticket_id=ticket_id,
                    alert_type=condition["alert_type"],
                    description=condition["description"]
                )
                created_alerts.append(alert)
        
        return created_alerts

    def get_alert(self, alert_id: str) -> Optional[Alert]:
        return self.alerts.get(alert_id)

    def get_alert_by_ticket_and_type(
        self,
        ticket_id: str,
        alert_type: str
    ) -> Optional[Alert]:
        for alert in self.alerts.values():
            if alert.ticket_id == ticket_id and alert.alert_type == alert_type:
                return alert
        return None

    def get_alerts_by_ticket(self, ticket_id: str) -> List[Alert]:
        return [
            alert for alert in self.alerts.values()
            if alert.ticket_id == ticket_id
        ]

    def get_active_alerts(self) -> List[Alert]:
        return [
            alert for alert in self.alerts.values()
            if not alert.is_resolved
        ]

    def get_resolved_alerts(self) -> List[Alert]:
        return [
            alert for alert in self.alerts.values()
            if alert.is_resolved
        ]

    def get_all_alerts(self) -> List[Alert]:
        return list(self.alerts.values())

    def resolve_alert(
        self,
        alert_id: str,
        notes: Optional[str] = None
    ) -> Optional[Alert]:
        alert = self.get_alert(alert_id)
        
        if alert is None:
            return None
        
        if alert.is_resolved:
            return alert
        
        alert.is_resolved = True
        alert.resolved_at = datetime.now()
        
        return alert

    def resolve_alerts_by_ticket(
        self,
        ticket_id: str,
        notes: Optional[str] = None
    ) -> List[Alert]:
        resolved_alerts = []
        
        for alert in self.get_alerts_by_ticket(ticket_id):
            if not alert.is_resolved:
                resolved = self.resolve_alert(alert.alert_id, notes)
                if resolved:
                    resolved_alerts.append(resolved)
        
        return resolved_alerts

    def get_alert_statistics(self) -> Dict:
        total = len(self.alerts)
        active = len(self.get_active_alerts())
        resolved = len(self.get_resolved_alerts())
        
        alert_type_counts: Dict[str, int] = {}
        for alert in self.alerts.values():
            alert_type_counts[alert.alert_type] = alert_type_counts.get(alert.alert_type, 0) + 1
        
        return {
            "total_alerts": total,
            "active_alerts": active,
            "resolved_alerts": resolved,
            "alert_type_distribution": alert_type_counts,
            "resolution_rate": (resolved / total * 100) if total > 0 else 0
        }


alert_manager = AlertManager()
