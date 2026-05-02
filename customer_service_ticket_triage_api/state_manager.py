from datetime import datetime
from typing import Optional, List
from enum import Enum

from config import (
    TicketStatus,
    STATUS_TRANSITIONS
)


class StateTransitionError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)


class StateManager:
    def __init__(self):
        self.transitions = STATUS_TRANSITIONS

    def can_transition(
        self, 
        current_status: TicketStatus, 
        target_status: TicketStatus
    ) -> bool:
        allowed_transitions = self.transitions.get(current_status, [])
        return target_status in allowed_transitions

    def get_allowed_transitions(
        self, 
        current_status: TicketStatus
    ) -> List[TicketStatus]:
        return self.transitions.get(current_status, [])

    def validate_transition(
        self, 
        current_status: TicketStatus, 
        target_status: TicketStatus
    ) -> None:
        if current_status == target_status:
            return
        
        if not self.can_transition(current_status, target_status):
            allowed = self.get_allowed_transitions(current_status)
            allowed_str = ", ".join([s.value for s in allowed]) if allowed else "无"
            raise StateTransitionError(
                f"状态流转不允许: 从 '{current_status.value}' 不能流转到 '{target_status.value}'。"
                f"允许的流转: {allowed_str}"
            )

    def transition(
        self, 
        current_status: TicketStatus, 
        target_status: TicketStatus,
        ticket_id: Optional[str] = None
    ) -> dict:
        self.validate_transition(current_status, target_status)
        
        transition_info = {
            "ticket_id": ticket_id,
            "from_status": current_status,
            "to_status": target_status,
            "transition_time": datetime.now(),
            "success": True
        }
        
        return transition_info

    def get_status_description(self, status: TicketStatus) -> str:
        descriptions = {
            TicketStatus.PENDING: "工单已创建，等待分配处理组",
            TicketStatus.ASSIGNED: "工单已分配到处理组，等待专员处理",
            TicketStatus.PROCESSING: "工单正在处理中",
            TicketStatus.RESOLVED: "工单已解决，等待用户确认或系统自动关闭",
            TicketStatus.CLOSED: "工单已关闭，流程结束"
        }
        return descriptions.get(status, "未知状态")

    def is_terminal_status(self, status: TicketStatus) -> bool:
        return status == TicketStatus.CLOSED

    def get_initial_status(self) -> TicketStatus:
        return TicketStatus.PENDING

    def get_default_assigned_status(self) -> TicketStatus:
        return TicketStatus.ASSIGNED

    def get_default_processing_status(self) -> TicketStatus:
        return TicketStatus.PROCESSING

    def get_default_resolved_status(self) -> TicketStatus:
        return TicketStatus.RESOLVED

    def get_default_closed_status(self) -> TicketStatus:
        return TicketStatus.CLOSED

    def suggest_next_status(
        self, 
        current_status: TicketStatus, 
        action: str
    ) -> Optional[TicketStatus]:
        action_map = {
            "assign": {
                TicketStatus.PENDING: TicketStatus.ASSIGNED,
                TicketStatus.PROCESSING: TicketStatus.ASSIGNED,
            },
            "start_processing": {
                TicketStatus.ASSIGNED: TicketStatus.PROCESSING,
                TicketStatus.PENDING: TicketStatus.PROCESSING,
            },
            "resolve": {
                TicketStatus.PROCESSING: TicketStatus.RESOLVED,
                TicketStatus.ASSIGNED: TicketStatus.RESOLVED,
            },
            "close": {
                TicketStatus.RESOLVED: TicketStatus.CLOSED,
                TicketStatus.PENDING: TicketStatus.CLOSED,
                TicketStatus.ASSIGNED: TicketStatus.CLOSED,
                TicketStatus.PROCESSING: TicketStatus.CLOSED,
            },
            "reopen": {
                TicketStatus.RESOLVED: TicketStatus.PROCESSING,
                TicketStatus.CLOSED: TicketStatus.PROCESSING,
            }
        }
        
        if action not in action_map:
            return None
        
        status_map = action_map[action]
        if current_status not in status_map:
            return None
        
        target_status = status_map[current_status]
        if self.can_transition(current_status, target_status):
            return target_status
        
        return None


state_manager = StateManager()
