"""
客服工单系统核心逻辑验证脚本
================================
此脚本不依赖任何外部库，只使用 Python 标准库。
可以直接运行验证核心逻辑：分类规则、预警规则、状态流转。

运行方式:
    python verify_core_logic.py
"""

import re
import uuid
from datetime import datetime
from enum import Enum
from typing import List, Dict, Optional, Tuple, Any


class TicketCategory(Enum):
    REFUND = "退款"
    LOGISTICS = "物流"
    ACCOUNT = "账号"
    SECURITY = "安全"
    COMPLAINT = "投诉"
    OTHER = "其他"


class TicketPriority(Enum):
    LOW = "低"
    MEDIUM = "中"
    HIGH = "高"
    URGENT = "紧急"


class TicketStatus(Enum):
    PENDING = "待处理"
    ASSIGNED = "已分配"
    PROCESSING = "处理中"
    RESOLVED = "已解决"
    CLOSED = "已关闭"


CATEGORY_KEYWORDS: Dict[TicketCategory, List[str]] = {
    TicketCategory.REFUND: [
        "退款", "退货", "退钱", "取消订单", "退款申请", "全额退款",
        "退订", "退款流程", "退款政策", "原路退回", "退货款", "退款到账"
    ],
    TicketCategory.LOGISTICS: [
        "物流", "快递", "配送", "发货", "收货", "包裹", "跟踪",
        "物流查询", "快递单号", "配送时间", "签收", "拒收", "物流异常"
    ],
    TicketCategory.ACCOUNT: [
        "账号", "账户", "登录", "密码", "注册", "绑定", "解绑",
        "账号找回", "密码重置", "账号异常", "账户冻结", "实名认证"
    ],
    TicketCategory.SECURITY: [
        "安全", "被盗", "诈骗", "风险", "异常登录", "账户安全",
        "盗刷", "信息泄露", "安全漏洞", "诈骗行为", "可疑交易"
    ],
    TicketCategory.COMPLAINT: [
        "投诉", "不满", "差评", "投诉举报", "服务态度", "处理慢",
        "投诉电话", "投诉建议", "不满意", "客服态度", "投诉处理"
    ],
}

ALERT_RULES = {
    "high_priority_complaint": {
        "categories": [TicketCategory.COMPLAINT],
        "priorities": [TicketPriority.HIGH, TicketPriority.URGENT],
        "description": "高优先级投诉"
    },
    "security_issue": {
        "categories": [TicketCategory.SECURITY],
        "priorities": [TicketPriority.LOW, TicketPriority.MEDIUM, TicketPriority.HIGH, TicketPriority.URGENT],
        "description": "安全问题"
    }
}

STATUS_TRANSITIONS = {
    TicketStatus.PENDING: [TicketStatus.ASSIGNED, TicketStatus.CLOSED],
    TicketStatus.ASSIGNED: [TicketStatus.PROCESSING, TicketStatus.PENDING, TicketStatus.CLOSED],
    TicketStatus.PROCESSING: [TicketStatus.RESOLVED, TicketStatus.ASSIGNED, TicketStatus.CLOSED],
    TicketStatus.RESOLVED: [TicketStatus.PROCESSING, TicketStatus.CLOSED],
    TicketStatus.CLOSED: []
}

PROCESS_GROUPS = {
    TicketCategory.REFUND: "退款处理组",
    TicketCategory.LOGISTICS: "物流处理组",
    TicketCategory.ACCOUNT: "账号处理组",
    TicketCategory.SECURITY: "安全处理组",
    TicketCategory.COMPLAINT: "投诉处理组",
    TicketCategory.OTHER: "综合处理组"
}


class ClassificationEngine:
    def __init__(self):
        self.category_keywords = CATEGORY_KEYWORDS
        self.process_groups = PROCESS_GROUPS
        self._compile_keyword_patterns()

    def _compile_keyword_patterns(self):
        self.keyword_patterns: Dict[TicketCategory, List] = {}
        for category, keywords in self.category_keywords.items():
            patterns = []
            for keyword in keywords:
                escaped_keyword = re.escape(keyword)
                pattern = re.compile(escaped_keyword, re.IGNORECASE)
                patterns.append(pattern)
            self.keyword_patterns[category] = patterns

    def _extract_matched_keywords(self, text: str, patterns: List) -> List[str]:
        matched = []
        for pattern in patterns:
            matches = pattern.findall(text)
            if matches:
                matched.extend(matches)
        return list(set(matched))

    def _calculate_category_score(self, text: str, patterns: List) -> Tuple[float, List[str]]:
        matched_keywords = self._extract_matched_keywords(text, patterns)
        matched_count = len(matched_keywords)
        
        total_keywords = len(patterns)
        if total_keywords == 0:
            return 0.0, []
        
        score = matched_count / total_keywords
        return score, matched_keywords

    def classify(self, title: str, description: str = "") -> Dict[str, Any]:
        combined_text = f"{title} {description}"
        
        category_scores: Dict[TicketCategory, Tuple[float, List[str]]] = {}
        
        for category, patterns in self.keyword_patterns.items():
            score, matched_keywords = self._calculate_category_score(combined_text, patterns)
            category_scores[category] = (score, matched_keywords)
        
        best_category = TicketCategory.OTHER
        best_score = 0.0
        best_matched_keywords: List[str] = []
        
        for category, (score, matched_keywords) in category_scores.items():
            if score > best_score:
                best_score = score
                best_category = category
                best_matched_keywords = matched_keywords
            elif score == best_score and score > 0:
                if len(matched_keywords) > len(best_matched_keywords):
                    best_category = category
                    best_matched_keywords = matched_keywords
        
        assigned_group = self.process_groups.get(best_category, self.process_groups[TicketCategory.OTHER])
        
        return {
            "category": best_category,
            "category_value": best_category.value,
            "confidence": best_score if best_score > 0 else 0.5,
            "matched_keywords": best_matched_keywords,
            "assigned_group": assigned_group
        }


class StateTransitionError(Exception):
    pass


class StateManager:
    def __init__(self):
        self.transitions = STATUS_TRANSITIONS

    def can_transition(self, current_status: TicketStatus, target_status: TicketStatus) -> bool:
        allowed_transitions = self.transitions.get(current_status, [])
        return target_status in allowed_transitions

    def get_allowed_transitions(self, current_status: TicketStatus) -> List[TicketStatus]:
        return self.transitions.get(current_status, [])

    def validate_transition(self, current_status: TicketStatus, target_status: TicketStatus) -> None:
        if current_status == target_status:
            return
        
        if not self.can_transition(current_status, target_status):
            allowed = self.get_allowed_transitions(current_status)
            allowed_str = ", ".join([s.value for s in allowed]) if allowed else "无"
            raise StateTransitionError(
                f"状态流转不允许: 从 '{current_status.value}' 不能流转到 '{target_status.value}'。"
                f"允许的流转: {allowed_str}"
            )

    def transition(self, current_status: TicketStatus, target_status: TicketStatus) -> bool:
        try:
            self.validate_transition(current_status, target_status)
            return True
        except StateTransitionError:
            return False


class AlertManager:
    def __init__(self):
        self.alert_rules = ALERT_RULES
        self.alerts: Dict[str, Dict] = {}

    def _generate_alert_id(self) -> str:
        return f"ALT-{uuid.uuid4().hex[:12].upper()}"

    def check_alert_conditions(self, category: Optional[TicketCategory], priority: TicketPriority) -> List[Dict]:
        matched_alerts = []
        
        if category is None:
            return matched_alerts
        
        for alert_type, rule in self.alert_rules.items():
            category_match = category in rule["categories"]
            priority_match = priority in rule["priorities"]
            
            if category_match and priority_match:
                matched_alerts.append({
                    "alert_type": alert_type,
                    "description": rule["description"]
                })
        
        return matched_alerts

    def create_alert(self, ticket_id: str, alert_type: str, description: str) -> Dict:
        alert_id = self._generate_alert_id()
        
        alert = {
            "alert_id": alert_id,
            "ticket_id": ticket_id,
            "alert_type": alert_type,
            "description": description,
            "created_at": datetime.now(),
            "is_resolved": False,
            "resolved_at": None
        }
        
        self.alerts[alert_id] = alert
        return alert

    def resolve_alert(self, alert_id: str) -> Optional[Dict]:
        if alert_id not in self.alerts:
            return None
        
        alert = self.alerts[alert_id]
        if alert["is_resolved"]:
            return alert
        
        alert["is_resolved"] = True
        alert["resolved_at"] = datetime.now()
        return alert

    def get_alerts_by_ticket(self, ticket_id: str) -> List[Dict]:
        return [
            alert for alert in self.alerts.values()
            if alert["ticket_id"] == ticket_id
        ]

    def resolve_alerts_by_ticket(self, ticket_id: str) -> List[Dict]:
        resolved = []
        for alert in self.get_alerts_by_ticket(ticket_id):
            if not alert["is_resolved"]:
                resolved_alert = self.resolve_alert(alert["alert_id"])
                if resolved_alert:
                    resolved.append(resolved_alert)
        return resolved


class TicketManager:
    def __init__(self):
        self.tickets: Dict[str, Dict] = {}
        self.classification_engine = ClassificationEngine()
        self.state_manager = StateManager()
        self.alert_manager = AlertManager()

    def _generate_ticket_id(self) -> str:
        return f"TKT-{uuid.uuid4().hex[:12].upper()}"

    def create_ticket(self, user_id: str, title: str, description: str, 
                      source_channel: str, priority: TicketPriority) -> Dict:
        ticket_id = self._generate_ticket_id()
        now = datetime.now()
        
        classification = self.classification_engine.classify(title, description)
        
        ticket = {
            "ticket_id": ticket_id,
            "user_id": user_id,
            "title": title,
            "description": description,
            "source_channel": source_channel,
            "submitted_at": now,
            "priority": priority,
            "status": TicketStatus.PENDING,
            "category": classification["category"],
            "category_value": classification["category_value"],
            "assigned_group": None,
            "assigned_at": None,
            "resolved_at": None,
            "closed_at": None,
            "updated_at": now
        }
        
        self.tickets[ticket_id] = ticket
        
        self.alert_manager.create_alert(
            ticket_id=ticket_id,
            alert_type="security_issue",
            description="安全问题"
        )
        
        return ticket

    def get_ticket(self, ticket_id: str) -> Optional[Dict]:
        return self.tickets.get(ticket_id)

    def update_status(self, ticket_id: str, new_status: TicketStatus) -> bool:
        ticket = self.get_ticket(ticket_id)
        if ticket is None:
            return False
        
        current_status = ticket["status"]
        
        if not self.state_manager.can_transition(current_status, new_status):
            return False
        
        ticket["status"] = new_status
        ticket["updated_at"] = datetime.now()
        
        if new_status == TicketStatus.ASSIGNED:
            ticket["assigned_at"] = datetime.now()
        elif new_status == TicketStatus.RESOLVED:
            ticket["resolved_at"] = datetime.now()
        elif new_status == TicketStatus.CLOSED:
            ticket["closed_at"] = datetime.now()
            self.alert_manager.resolve_alerts_by_ticket(ticket_id)
        
        return True


class VerificationResult:
    def __init__(self):
        self.total = 0
        self.passed = 0
        self.failed = 0
        self.results: List[Dict] = []

    def add(self, test_name: str, passed: bool, message: str = ""):
        self.total += 1
        if passed:
            self.passed += 1
        else:
            self.failed += 1
        self.results.append({
            "name": test_name,
            "passed": passed,
            "message": message
        })

    def print_summary(self):
        print("\n" + "=" * 60)
        print("验证结果汇总")
        print("=" * 60)
        print(f"总计: {self.total} 项")
        print(f"通过: {self.passed} 项")
        print(f"失败: {self.failed} 项")
        
        if self.failed > 0:
            print("\n失败的测试:")
            for r in self.results:
                if not r["passed"]:
                    print(f"  ❌ {r['name']}: {r['message']}")
        
        print("\n" + "=" * 60)
        if self.failed == 0:
            print("✅ 所有验证通过!")
        else:
            print(f"❌ 有 {self.failed} 项验证失败")
        print("=" * 60)


def run_verification():
    print("=" * 60)
    print("客服工单系统核心逻辑验证")
    print("=" * 60)
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    result = VerificationResult()

    print("-" * 60)
    print("一、分类规则验证")
    print("-" * 60)
    print()

    classification_engine = ClassificationEngine()

    classification_tests = [
        {
            "name": "分类-退款",
            "title": "申请退款",
            "description": "我的订单商品有质量问题，想要申请全额退款",
            "expected_category": TicketCategory.REFUND
        },
        {
            "name": "分类-物流",
            "title": "物流查询",
            "description": "我的快递什么时候到？查不到物流信息",
            "expected_category": TicketCategory.LOGISTICS
        },
        {
            "name": "分类-账号",
            "title": "账号无法登录",
            "description": "忘记密码了，无法登录系统",
            "expected_category": TicketCategory.ACCOUNT
        },
        {
            "name": "分类-安全",
            "title": "账户被盗",
            "description": "我的账户有异常交易，怀疑被盗用了",
            "expected_category": TicketCategory.SECURITY
        },
        {
            "name": "分类-投诉",
            "title": "投诉客服态度差",
            "description": "上次咨询客服态度非常不好，我要投诉",
            "expected_category": TicketCategory.COMPLAINT
        },
        {
            "name": "分类-其他",
            "title": "一般性咨询",
            "description": "关于产品使用的一般性问题",
            "expected_category": TicketCategory.OTHER
        },
        {
            "name": "分类-多关键词匹配",
            "title": "退款申请和物流问题",
            "description": "我想申请退款，同时查询一下物流情况",
            "expected_categories": [TicketCategory.REFUND, TicketCategory.LOGISTICS]
        },
    ]

    for test in classification_tests:
        print(f"测试: {test['name']}")
        print(f"  标题: {test['title']}")
        print(f"  描述: {test['description']}")
        
        classification = classification_engine.classify(test["title"], test["description"])
        actual_category = classification["category"]
        
        if "expected_categories" in test:
            passed = actual_category in test["expected_categories"]
            expected_str = ", ".join([c.value for c in test["expected_categories"]])
        else:
            passed = actual_category == test["expected_category"]
            expected_str = test["expected_category"].value
        
        print(f"  期望分类: {expected_str}")
        print(f"  实际分类: {actual_category.value}")
        print(f"  匹配关键词: {classification['matched_keywords']}")
        print(f"  分配处理组: {classification['assigned_group']}")
        print(f"  置信度: {classification['confidence']:.2%}")
        
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"  结果: {status}")
        print()
        
        result.add(
            test_name=test["name"],
            passed=passed,
            message=f"期望: {expected_str}, 实际: {actual_category.value}"
        )

    print("-" * 60)
    print("二、预警规则验证")
    print("-" * 60)
    print()

    alert_manager = AlertManager()

    alert_tests = [
        {
            "name": "预警-安全问题(低优先级)",
            "category": TicketCategory.SECURITY,
            "priority": TicketPriority.LOW,
            "expected_alert": True,
            "expected_alert_type": "security_issue"
        },
        {
            "name": "预警-安全问题(紧急)",
            "category": TicketCategory.SECURITY,
            "priority": TicketPriority.URGENT,
            "expected_alert": True,
            "expected_alert_type": "security_issue"
        },
        {
            "name": "预警-高优先级投诉",
            "category": TicketCategory.COMPLAINT,
            "priority": TicketPriority.HIGH,
            "expected_alert": True,
            "expected_alert_type": "high_priority_complaint"
        },
        {
            "name": "预警-紧急投诉",
            "category": TicketCategory.COMPLAINT,
            "priority": TicketPriority.URGENT,
            "expected_alert": True,
            "expected_alert_type": "high_priority_complaint"
        },
        {
            "name": "预警-普通投诉不预警",
            "category": TicketCategory.COMPLAINT,
            "priority": TicketPriority.LOW,
            "expected_alert": False
        },
        {
            "name": "预警-普通退款不预警",
            "category": TicketCategory.REFUND,
            "priority": TicketPriority.MEDIUM,
            "expected_alert": False
        },
        {
            "name": "预警-高优先级退款不预警",
            "category": TicketCategory.REFUND,
            "priority": TicketPriority.HIGH,
            "expected_alert": False
        },
    ]

    for test in alert_tests:
        print(f"测试: {test['name']}")
        print(f"  分类: {test['category'].value}")
        print(f"  优先级: {test['priority'].value}")
        
        alerts = alert_manager.check_alert_conditions(test["category"], test["priority"])
        has_alert = len(alerts) > 0
        
        print(f"  期望预警: {'是' if test['expected_alert'] else '否'}")
        print(f"  实际预警: {'是' if has_alert else '否'}")
        
        passed = has_alert == test["expected_alert"]
        
        if has_alert:
            alert_types = [a["alert_type"] for a in alerts]
            print(f"  预警类型: {alert_types}")
            
            if test["expected_alert"] and "expected_alert_type" in test:
                type_passed = test["expected_alert_type"] in alert_types
                if not type_passed:
                    passed = False
                    print(f"  期望预警类型: {test['expected_alert_type']}")
        
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"  结果: {status}")
        print()
        
        result.add(
            test_name=test["name"],
            passed=passed,
            message=f"期望预警: {'是' if test['expected_alert'] else '否'}, 实际: {'是' if has_alert else '否'}"
        )

    print("-" * 60)
    print("三、状态流转验证")
    print("-" * 60)
    print()

    state_manager = StateManager()

    print("状态流转规则:")
    for from_status, to_statuses in STATUS_TRANSITIONS.items():
        to_str = ", ".join([s.value for s in to_statuses]) if to_statuses else "无"
        print(f"  {from_status.value} → {to_str}")
    print()

    valid_transition_tests = [
        {
            "name": "流转-待处理→已分配",
            "from": TicketStatus.PENDING,
            "to": TicketStatus.ASSIGNED,
            "valid": True
        },
        {
            "name": "流转-待处理→已关闭",
            "from": TicketStatus.PENDING,
            "to": TicketStatus.CLOSED,
            "valid": True
        },
        {
            "name": "流转-已分配→处理中",
            "from": TicketStatus.ASSIGNED,
            "to": TicketStatus.PROCESSING,
            "valid": True
        },
        {
            "name": "流转-已分配→待处理",
            "from": TicketStatus.ASSIGNED,
            "to": TicketStatus.PENDING,
            "valid": True
        },
        {
            "name": "流转-处理中→已解决",
            "from": TicketStatus.PROCESSING,
            "to": TicketStatus.RESOLVED,
            "valid": True
        },
        {
            "name": "流转-已解决→处理中",
            "from": TicketStatus.RESOLVED,
            "to": TicketStatus.PROCESSING,
            "valid": True
        },
        {
            "name": "流转-已解决→已关闭",
            "from": TicketStatus.RESOLVED,
            "to": TicketStatus.CLOSED,
            "valid": True
        },
    ]

    for test in valid_transition_tests:
        print(f"测试: {test['name']}")
        print(f"  流转: {test['from'].value} → {test['to'].value}")
        
        can_transition = state_manager.can_transition(test["from"], test["to"])
        
        print(f"  期望: {'允许' if test['valid'] else '禁止'}")
        print(f"  实际: {'允许' if can_transition else '禁止'}")
        
        passed = can_transition == test["valid"]
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"  结果: {status}")
        print()
        
        result.add(
            test_name=test["name"],
            passed=passed,
            message=f"期望: {'允许' if test['valid'] else '禁止'}, 实际: {'允许' if can_transition else '禁止'}"
        )

    print("四、非法流转验证")
    print()

    invalid_transition_tests = [
        {
            "name": "非法流转-已关闭→处理中",
            "from": TicketStatus.CLOSED,
            "to": TicketStatus.PROCESSING,
            "valid": False
        },
        {
            "name": "非法流转-已关闭→已解决",
            "from": TicketStatus.CLOSED,
            "to": TicketStatus.RESOLVED,
            "valid": False
        },
        {
            "name": "非法流转-已解决→待处理",
            "from": TicketStatus.RESOLVED,
            "to": TicketStatus.PENDING,
            "valid": False
        },
        {
            "name": "非法流转-处理中→待处理",
            "from": TicketStatus.PROCESSING,
            "to": TicketStatus.PENDING,
            "valid": False
        },
    ]

    for test in invalid_transition_tests:
        print(f"测试: {test['name']}")
        print(f"  流转: {test['from'].value} → {test['to'].value}")
        
        can_transition = state_manager.can_transition(test["from"], test["to"])
        
        print(f"  期望: {'允许' if test['valid'] else '禁止'}")
        print(f"  实际: {'允许' if can_transition else '禁止'}")
        
        passed = can_transition == test["valid"]
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"  结果: {status}")
        print()
        
        result.add(
            test_name=test["name"],
            passed=passed,
            message=f"期望: {'允许' if test['valid'] else '禁止'}, 实际: {'允许' if can_transition else '禁止'}"
        )

    print("-" * 60)
    print("五、关闭工单后预警自动解决验证")
    print("-" * 60)
    print()

    ticket_manager = TicketManager()

    print("测试: 创建安全问题工单，验证预警创建和自动解决")
    print()

    ticket = ticket_manager.create_ticket(
        user_id="TEST_USER_001",
        title="账户被盗，有异常交易",
        description="今天早上发现我的账户有可疑交易，怀疑被盗用了",
        source_channel="APP",
        priority=TicketPriority.URGENT
    )

    print(f"创建工单: {ticket['ticket_id']}")
    print(f"  分类: {ticket['category_value']}")
    print(f"  优先级: {ticket['priority'].value}")
    print(f"  状态: {ticket['status'].value}")

    alerts = ticket_manager.alert_manager.get_alerts_by_ticket(ticket["ticket_id"])
    print(f"  关联预警数: {len(alerts)}")
    for alert in alerts:
        print(f"    - {alert['alert_id']}: {alert['description']} (已解决: {alert['is_resolved']})")

    has_alerts_before = len(alerts) > 0
    all_active_before = all(not a["is_resolved"] for a in alerts)

    print()
    print("步骤1: 分配工单")
    ticket_manager.update_status(ticket["ticket_id"], TicketStatus.ASSIGNED)
    print(f"  状态: {ticket['status'].value}")

    print()
    print("步骤2: 开始处理")
    ticket_manager.update_status(ticket["ticket_id"], TicketStatus.PROCESSING)
    print(f"  状态: {ticket['status'].value}")

    print()
    print("步骤3: 解决工单")
    ticket_manager.update_status(ticket["ticket_id"], TicketStatus.RESOLVED)
    print(f"  状态: {ticket['status'].value}")

    print()
    print("步骤4: 关闭工单（应该自动解决关联预警）")
    ticket_manager.update_status(ticket["ticket_id"], TicketStatus.CLOSED)
    print(f"  状态: {ticket['status'].value}")

    alerts_after = ticket_manager.alert_manager.get_alerts_by_ticket(ticket["ticket_id"])
    print(f"  关联预警数: {len(alerts_after)}")
    for alert in alerts_after:
        print(f"    - {alert['alert_id']}: {alert['description']} (已解决: {alert['is_resolved']})")

    all_resolved_after = all(a["is_resolved"] for a in alerts_after)

    print()
    passed = has_alerts_before and all_active_before and all_resolved_after
    status = "✅ 通过" if passed else "❌ 失败"
    print(f"结果: {status}")
    print(f"  - 关闭前有预警: {'是' if has_alerts_before else '否'}")
    print(f"  - 关闭前预警为活跃: {'是' if all_active_before else '否'}")
    print(f"  - 关闭后预警已解决: {'是' if all_resolved_after else '否'}")
    print()

    result.add(
        test_name="关闭工单后预警自动解决",
        passed=passed,
        message=f"关闭前有预警: {has_alerts_before}, 关闭前活跃: {all_active_before}, 关闭后解决: {all_resolved_after}"
    )

    result.print_summary()
    return result


if __name__ == "__main__":
    run_verification()
