from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from enum import Enum

from config import (
    TicketCategory,
    TicketPriority,
    TicketStatus,
    SourceChannel,
    PROCESS_GROUPS
)


class TicketCreate(BaseModel):
    user_id: str = Field(..., description="用户ID")
    title: str = Field(..., min_length=1, max_length=200, description="工单标题")
    description: str = Field(..., min_length=1, description="工单描述")
    source_channel: SourceChannel = Field(..., description="来源渠道")
    priority: TicketPriority = Field(default=TicketPriority.MEDIUM, description="紧急程度")


class Ticket(BaseModel):
    ticket_id: str = Field(..., description="工单ID")
    user_id: str = Field(..., description="用户ID")
    title: str = Field(..., description="工单标题")
    description: str = Field(..., description="工单描述")
    source_channel: SourceChannel = Field(..., description="来源渠道")
    submitted_at: datetime = Field(default_factory=datetime.now, description="提交时间")
    priority: TicketPriority = Field(default=TicketPriority.MEDIUM, description="紧急程度")
    status: TicketStatus = Field(default=TicketStatus.PENDING, description="当前状态")
    category: Optional[TicketCategory] = Field(default=None, description="工单分类")
    assigned_group: Optional[str] = Field(default=None, description="分配的处理组")
    assigned_at: Optional[datetime] = Field(default=None, description="分配时间")
    resolved_at: Optional[datetime] = Field(default=None, description="解决时间")
    closed_at: Optional[datetime] = Field(default=None, description="关闭时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="最后更新时间")


class TicketUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200, description="工单标题")
    description: Optional[str] = Field(None, min_length=1, description="工单描述")
    priority: Optional[TicketPriority] = Field(None, description="紧急程度")
    status: Optional[TicketStatus] = Field(None, description="当前状态")


class Alert(BaseModel):
    alert_id: str = Field(..., description="预警ID")
    ticket_id: str = Field(..., description="工单ID")
    alert_type: str = Field(..., description="预警类型")
    description: str = Field(..., description="预警描述")
    created_at: datetime = Field(default_factory=datetime.now, description="预警创建时间")
    is_resolved: bool = Field(default=False, description="是否已处理")
    resolved_at: Optional[datetime] = Field(default=None, description="处理时间")


class AlertResolve(BaseModel):
    notes: Optional[str] = Field(None, description="处理备注")


class ProcessGroup(BaseModel):
    name: str = Field(..., description="处理组名称")
    category: TicketCategory = Field(..., description="负责分类")
    description: Optional[str] = Field(None, description="处理组描述")


class TicketQuery(BaseModel):
    user_id: Optional[str] = Field(None, description="用户ID")
    status: Optional[TicketStatus] = Field(None, description="状态")
    category: Optional[TicketCategory] = Field(None, description="分类")
    priority: Optional[TicketPriority] = Field(None, description="优先级")
    assigned_group: Optional[str] = Field(None, description="处理组")
    limit: int = Field(default=20, ge=1, le=100, description="返回数量限制")
    offset: int = Field(default=0, ge=0, description="偏移量")


class PaginatedTickets(BaseModel):
    total: int = Field(..., description="总数")
    limit: int = Field(..., description="每页数量")
    offset: int = Field(..., description="偏移量")
    tickets: List[Ticket] = Field(..., description="工单列表")


class ClassificationResult(BaseModel):
    category: TicketCategory = Field(..., description="分类结果")
    confidence: float = Field(..., ge=0, le=1, description="置信度")
    matched_keywords: List[str] = Field(default_factory=list, description="匹配到的关键词")
    assigned_group: str = Field(..., description="分配的处理组")
