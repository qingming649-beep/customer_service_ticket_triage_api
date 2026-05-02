import pytest
from datetime import datetime

from config import (
    TicketCategory,
    TicketPriority,
    TicketStatus,
    SourceChannel,
    PROCESS_GROUPS,
    ALERT_RULES,
    STATUS_TRANSITIONS
)
from models import (
    TicketCreate,
    TicketUpdate,
    TicketQuery
)
from data_store import ticket_store
from classification_engine import classification_engine
from state_manager import state_manager, StateTransitionError
from alert_manager import alert_manager


class TestClassificationEngine:
    @pytest.mark.parametrize("title,description,expected_category", [
        ("申请退款", "我的订单不满意，想要退款", TicketCategory.REFUND),
        ("物流查询", "我的快递什么时候到？", TicketCategory.LOGISTICS),
        ("账号无法登录", "忘记密码了，无法登录", TicketCategory.ACCOUNT),
        ("账户被盗", "我的账户被盗用了，有异常交易", TicketCategory.SECURITY),
        ("投诉客服态度差", "上次咨询客服态度非常不好", TicketCategory.COMPLAINT),
    ])
    def test_classification_by_category(self, title, description, expected_category):
        result = classification_engine.classify(title=title, description=description)
        assert result.category == expected_category
        assert len(result.matched_keywords) > 0
        assert result.assigned_group == PROCESS_GROUPS[expected_category]

    def test_classification_with_multiple_keywords(self):
        title = "退款申请和物流问题"
        description = "我想申请退款，同时查询一下物流情况"
        result, scores = classification_engine.classify_with_details(title, description)
        assert result.category in [TicketCategory.REFUND, TicketCategory.LOGISTICS]
        assert scores[result.category] > 0

    def test_classification_other_category(self):
        title = "一般性咨询"
        description = "关于产品使用的一般性问题"
        result = classification_engine.classify(title=title, description=description)
        assert result.category == TicketCategory.OTHER
        assert result.assigned_group == PROCESS_GROUPS[TicketCategory.OTHER]

    def test_classification_confidence(self):
        title = "申请退款退货退款"
        description = "我的订单不满意，想要退款，申请全额退款"
        result = classification_engine.classify(title=title, description=description)
        assert result.confidence > 0.5


class TestStateManager:
    def test_initial_status(self):
        assert state_manager.get_initial_status() == TicketStatus.PENDING

    def test_allowed_transitions_from_pending(self):
        allowed = state_manager.get_allowed_transitions(TicketStatus.PENDING)
        assert TicketStatus.ASSIGNED in allowed
        assert TicketStatus.CLOSED in allowed

    def test_allowed_transitions_from_assigned(self):
        allowed = state_manager.get_allowed_transitions(TicketStatus.ASSIGNED)
        assert TicketStatus.PROCESSING in allowed
        assert TicketStatus.PENDING in allowed
        assert TicketStatus.CLOSED in allowed

    def test_allowed_transitions_from_processing(self):
        allowed = state_manager.get_allowed_transitions(TicketStatus.PROCESSING)
        assert TicketStatus.RESOLVED in allowed
        assert TicketStatus.ASSIGNED in allowed
        assert TicketStatus.CLOSED in allowed

    def test_valid_transition(self):
        result = state_manager.transition(
            current_status=TicketStatus.PENDING,
            target_status=TicketStatus.ASSIGNED
        )
        assert result["success"] is True
        assert result["from_status"] == TicketStatus.PENDING
        assert result["to_status"] == TicketStatus.ASSIGNED

    def test_invalid_transition(self):
        with pytest.raises(StateTransitionError):
            state_manager.validate_transition(
                current_status=TicketStatus.CLOSED,
                target_status=TicketStatus.PROCESSING
            )

    def test_same_status_transition(self):
        state_manager.validate_transition(
            current_status=TicketStatus.PENDING,
            target_status=TicketStatus.PENDING
        )

    def test_suggest_next_status(self):
        result = state_manager.suggest_next_status(
            current_status=TicketStatus.ASSIGNED,
            action="start_processing"
        )
        assert result == TicketStatus.PROCESSING

    def test_terminal_status(self):
        assert state_manager.is_terminal_status(TicketStatus.CLOSED) is True
        assert state_manager.is_terminal_status(TicketStatus.PENDING) is False

    def test_status_description(self):
        desc = state_manager.get_status_description(TicketStatus.PENDING)
        assert "等待分配" in desc


class TestAlertManager:
    def setup_method(self):
        alert_manager.alerts = {}

    def test_check_alert_conditions_security(self):
        alerts = alert_manager.check_alert_conditions(
            category=TicketCategory.SECURITY,
            priority=TicketPriority.LOW
        )
        assert len(alerts) == 1
        assert alerts[0]["alert_type"] == "security_issue"

    def test_check_alert_conditions_high_priority_complaint(self):
        alerts = alert_manager.check_alert_conditions(
            category=TicketCategory.COMPLAINT,
            priority=TicketPriority.HIGH
        )
        assert len(alerts) == 1
        assert alerts[0]["alert_type"] == "high_priority_complaint"

    def test_check_alert_conditions_low_priority_complaint(self):
        alerts = alert_manager.check_alert_conditions(
            category=TicketCategory.COMPLAINT,
            priority=TicketPriority.LOW
        )
        assert len(alerts) == 0

    def test_create_alert(self):
        alert = alert_manager.create_alert(
            ticket_id="TKT-TEST001",
            alert_type="security_issue",
            description="安全问题预警"
        )
        assert alert.alert_id.startswith("ALT-")
        assert alert.ticket_id == "TKT-TEST001"
        assert alert.is_resolved is False

    def test_process_ticket_alerts(self):
        alerts = alert_manager.process_ticket_alerts(
            ticket_id="TKT-TEST002",
            category=TicketCategory.SECURITY,
            priority=TicketPriority.MEDIUM
        )
        assert len(alerts) == 1
        assert alerts[0].alert_type == "security_issue"

    def test_resolve_alert(self):
        alert = alert_manager.create_alert(
            ticket_id="TKT-TEST003",
            alert_type="security_issue",
            description="安全问题"
        )
        resolved = alert_manager.resolve_alert(alert.alert_id)
        assert resolved.is_resolved is True
        assert resolved.resolved_at is not None

    def test_get_active_alerts(self):
        alert1 = alert_manager.create_alert("TKT1", "security_issue", "desc1")
        alert2 = alert_manager.create_alert("TKT2", "high_priority_complaint", "desc2")
        alert_manager.resolve_alert(alert2.alert_id)
        
        active = alert_manager.get_active_alerts()
        assert len(active) == 1
        assert active[0].alert_id == alert1.alert_id

    def test_alert_statistics(self):
        alert_manager.create_alert("TKT1", "security_issue", "desc1")
        alert2 = alert_manager.create_alert("TKT2", "high_priority_complaint", "desc2")
        alert_manager.resolve_alert(alert2.alert_id)
        
        stats = alert_manager.get_alert_statistics()
        assert stats["total_alerts"] == 2
        assert stats["active_alerts"] == 1
        assert stats["resolved_alerts"] == 1


class TestTicketStore:
    def setup_method(self):
        ticket_store.tickets = {}
        alert_manager.alerts = {}

    def test_create_ticket(self):
        ticket_create = TicketCreate(
            user_id="USER001",
            title="申请退款",
            description="我的订单不满意，想要退款",
            source_channel=SourceChannel.WEB,
            priority=TicketPriority.MEDIUM
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        assert ticket.ticket_id.startswith("TKT-")
        assert ticket.user_id == "USER001"
        assert ticket.status == TicketStatus.PENDING
        assert ticket.category == TicketCategory.REFUND
        assert ticket.assigned_group is None

    def test_get_ticket(self):
        ticket_create = TicketCreate(
            user_id="USER002",
            title="测试工单",
            description="测试描述",
            source_channel=SourceChannel.APP
        )
        created = ticket_store.create_ticket(ticket_create)
        found = ticket_store.get_ticket(created.ticket_id)
        
        assert found.ticket_id == created.ticket_id

    def test_get_nonexistent_ticket(self):
        found = ticket_store.get_ticket("TKT-NONEXISTENT")
        assert found is None

    def test_update_ticket_title(self):
        ticket_create = TicketCreate(
            user_id="USER003",
            title="原始标题",
            description="原始描述",
            source_channel=SourceChannel.WECHAT
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        update = TicketUpdate(title="更新后的标题")
        updated = ticket_store.update_ticket(ticket.ticket_id, update)
        
        assert updated.title == "更新后的标题"

    def test_update_ticket_priority(self):
        ticket_create = TicketCreate(
            user_id="USER004",
            title="测试",
            description="测试",
            source_channel=SourceChannel.WEB,
            priority=TicketPriority.LOW
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        update = TicketUpdate(priority=TicketPriority.HIGH)
        updated = ticket_store.update_ticket(ticket.ticket_id, update)
        
        assert updated.priority == TicketPriority.HIGH

    def test_assign_ticket_auto(self):
        ticket_create = TicketCreate(
            user_id="USER005",
            title="申请退款",
            description="退款申请",
            source_channel=SourceChannel.WEB
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        assigned = ticket_store.assign_ticket(ticket.ticket_id, auto_assign=True)
        
        assert assigned.assigned_group == PROCESS_GROUPS[TicketCategory.REFUND]
        assert assigned.status == TicketStatus.ASSIGNED
        assert assigned.assigned_at is not None

    def test_assign_ticket_manual(self):
        ticket_create = TicketCreate(
            user_id="USER006",
            title="测试",
            description="测试",
            source_channel=SourceChannel.WEB
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        assigned = ticket_store.assign_ticket(
            ticket.ticket_id,
            group_name="账号处理组",
            auto_assign=False
        )
        
        assert assigned.assigned_group == "账号处理组"

    def test_start_processing(self):
        ticket_create = TicketCreate(
            user_id="USER007",
            title="测试",
            description="测试",
            source_channel=SourceChannel.WEB
        )
        ticket = ticket_store.create_ticket(ticket_create)
        ticket = ticket_store.assign_ticket(ticket.ticket_id, auto_assign=True)
        
        started = ticket_store.start_processing(ticket.ticket_id)
        
        assert started.status == TicketStatus.PROCESSING

    def test_resolve_ticket(self):
        ticket_create = TicketCreate(
            user_id="USER008",
            title="测试",
            description="测试",
            source_channel=SourceChannel.WEB
        )
        ticket = ticket_store.create_ticket(ticket_create)
        ticket = ticket_store.assign_ticket(ticket.ticket_id, auto_assign=True)
        ticket = ticket_store.start_processing(ticket.ticket_id)
        
        resolved = ticket_store.resolve_ticket(ticket.ticket_id)
        
        assert resolved.status == TicketStatus.RESOLVED
        assert resolved.resolved_at is not None

    def test_close_ticket(self):
        ticket_create = TicketCreate(
            user_id="USER009",
            title="测试",
            description="测试",
            source_channel=SourceChannel.WEB
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        closed = ticket_store.close_ticket(ticket.ticket_id)
        
        assert closed.status == TicketStatus.CLOSED
        assert closed.closed_at is not None

    def test_query_tickets_by_status(self):
        for i in range(3):
            ticket_create = TicketCreate(
                user_id=f"USER{i}",
                title=f"测试工单{i}",
                description=f"描述{i}",
                source_channel=SourceChannel.WEB
            )
            ticket = ticket_store.create_ticket(ticket_create)
            if i == 0:
                ticket_store.assign_ticket(ticket.ticket_id, auto_assign=True)
        
        query = TicketQuery(status=TicketStatus.ASSIGNED)
        result = ticket_store.query_tickets(query)
        
        assert result.total == 1
        assert len(result.tickets) == 1

    def test_query_tickets_by_category(self):
        refund_ticket = TicketCreate(
            user_id="USER10",
            title="申请退款",
            description="退款",
            source_channel=SourceChannel.WEB
        )
        ticket_store.create_ticket(refund_ticket)
        
        logistics_ticket = TicketCreate(
            user_id="USER11",
            title="物流查询",
            description="物流",
            source_channel=SourceChannel.WEB
        )
        ticket_store.create_ticket(logistics_ticket)
        
        query = TicketQuery(category=TicketCategory.REFUND)
        result = ticket_store.query_tickets(query)
        
        assert result.total == 1
        assert result.tickets[0].category == TicketCategory.REFUND


class TestFullWorkflow:
    def setup_method(self):
        ticket_store.tickets = {}
        alert_manager.alerts = {}

    def test_complete_ticket_lifecycle(self):
        ticket_create = TicketCreate(
            user_id="USER_FULL",
            title="账户被盗，有异常交易",
            description="我的账户今天早上发现有可疑交易，怀疑被盗用了",
            source_channel=SourceChannel.APP,
            priority=TicketPriority.URGENT
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        assert ticket.status == TicketStatus.PENDING
        assert ticket.category == TicketCategory.SECURITY
        assert ticket.priority == TicketPriority.URGENT
        
        alerts = alert_manager.get_alerts_by_ticket(ticket.ticket_id)
        assert len(alerts) == 1
        assert alerts[0].alert_type == "security_issue"
        assert alerts[0].is_resolved is False
        
        ticket = ticket_store.assign_ticket(ticket.ticket_id, auto_assign=True)
        assert ticket.status == TicketStatus.ASSIGNED
        assert ticket.assigned_group == PROCESS_GROUPS[TicketCategory.SECURITY]
        
        ticket = ticket_store.start_processing(ticket.ticket_id)
        assert ticket.status == TicketStatus.PROCESSING
        
        ticket = ticket_store.resolve_ticket(ticket.ticket_id)
        assert ticket.status == TicketStatus.RESOLVED
        assert ticket.resolved_at is not None
        
        ticket = ticket_store.close_ticket(ticket.ticket_id)
        assert ticket.status == TicketStatus.CLOSED
        assert ticket.closed_at is not None
        
        alerts = alert_manager.get_alerts_by_ticket(ticket.ticket_id)
        assert all(alert.is_resolved for alert in alerts)

    def test_high_priority_complaint_alert(self):
        ticket_create = TicketCreate(
            user_id="USER_COMPLAINT",
            title="投诉客服态度极其恶劣",
            description="昨天打电话咨询问题，客服态度非常不好，要求投诉",
            source_channel=SourceChannel.PHONE,
            priority=TicketPriority.HIGH
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        assert ticket.category == TicketCategory.COMPLAINT
        
        alerts = alert_manager.get_alerts_by_ticket(ticket.ticket_id)
        assert len(alerts) == 1
        assert alerts[0].alert_type == "high_priority_complaint"

    def test_invalid_status_transition(self):
        ticket_create = TicketCreate(
            user_id="USER_INVALID",
            title="测试",
            description="测试",
            source_channel=SourceChannel.WEB
        )
        ticket = ticket_store.create_ticket(ticket_create)
        ticket = ticket_store.close_ticket(ticket.ticket_id)
        
        update = TicketUpdate(status=TicketStatus.PROCESSING)
        
        from state_manager import StateTransitionError
        with pytest.raises(StateTransitionError):
            ticket_store.update_ticket(ticket.ticket_id, update)

    def test_classification_update_on_description_change(self):
        ticket_create = TicketCreate(
            user_id="USER_CHANGE",
            title="一般性咨询",
            description="关于产品的问题",
            source_channel=SourceChannel.WEB
        )
        ticket = ticket_store.create_ticket(ticket_create)
        
        assert ticket.category == TicketCategory.OTHER
        
        update = TicketUpdate(
            description="我想申请退款，因为产品质量有问题"
        )
        updated = ticket_store.update_ticket(ticket.ticket_id, update)
        
        assert updated.category == TicketCategory.REFUND


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
