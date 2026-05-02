from enum import Enum
from typing import List, Dict


class TicketCategory(str, Enum):
    REFUND = "退款"
    LOGISTICS = "物流"
    ACCOUNT = "账号"
    SECURITY = "安全"
    COMPLAINT = "投诉"
    OTHER = "其他"


class TicketPriority(str, Enum):
    LOW = "低"
    MEDIUM = "中"
    HIGH = "高"
    URGENT = "紧急"


class TicketStatus(str, Enum):
    PENDING = "待处理"
    ASSIGNED = "已分配"
    PROCESSING = "处理中"
    RESOLVED = "已解决"
    CLOSED = "已关闭"


class SourceChannel(str, Enum):
    WEB = "官网"
    APP = "APP"
    WECHAT = "微信"
    PHONE = "电话"
    EMAIL = "邮件"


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
