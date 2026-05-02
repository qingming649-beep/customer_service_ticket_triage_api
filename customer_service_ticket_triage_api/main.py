from typing import Optional
from fastapi import FastAPI, HTTPException, Query, Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import (
    TicketStatus,
    TicketCategory,
    TicketPriority,
    SourceChannel,
    ALERT_RULES,
    STATUS_TRANSITIONS,
    CATEGORY_KEYWORDS
)
from models import (
    Ticket,
    TicketCreate,
    TicketUpdate,
    ProcessGroup,
    TicketQuery,
    PaginatedTickets,
    ClassificationResult,
    Alert,
    AlertResolve
)
from data_store import ticket_store
from classification_engine import classification_engine
from state_manager import state_manager, StateTransitionError
from alert_manager import alert_manager

app = FastAPI(
    title="客服工单自动分流系统",
    description="一个智能的客服工单自动分流后端服务，支持工单创建、查询、分类、分配和预警",
    version="1.0.0",
    contact={
        "name": "客服系统开发团队",
    },
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["系统"])
async def root():
    return {
        "message": "客服工单自动分流系统运行中",
        "version": "1.0.0",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }


@app.get("/health", tags=["系统"])
async def health_check():
    return {"status": "healthy"}


@app.post("/tickets", response_model=Ticket, tags=["工单管理"], status_code=201)
async def create_ticket(ticket: TicketCreate):
    try:
        created_ticket = ticket_store.create_ticket(ticket)
        return created_ticket
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/tickets", response_model=PaginatedTickets, tags=["工单管理"])
async def list_tickets(
    user_id: Optional[str] = Query(None, description="用户ID过滤"),
    status: Optional[TicketStatus] = Query(None, description="状态过滤"),
    category: Optional[TicketCategory] = Query(None, description="分类过滤"),
    priority: Optional[TicketPriority] = Query(None, description="优先级过滤"),
    assigned_group: Optional[str] = Query(None, description="处理组过滤"),
    limit: int = Query(20, ge=1, le=100, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量")
):
    query = TicketQuery(
        user_id=user_id,
        status=status,
        category=category,
        priority=priority,
        assigned_group=assigned_group,
        limit=limit,
        offset=offset
    )
    return ticket_store.query_tickets(query)


@app.get("/tickets/{ticket_id}", response_model=Ticket, tags=["工单管理"])
async def get_ticket(ticket_id: str = Path(..., description="工单ID")):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    return ticket


@app.put("/tickets/{ticket_id}", response_model=Ticket, tags=["工单管理"])
async def update_ticket(ticket_id: str, ticket_update: TicketUpdate):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    
    try:
        updated_ticket = ticket_store.update_ticket(ticket_id, ticket_update)
        return updated_ticket
    except StateTransitionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tickets/{ticket_id}/assign", response_model=Ticket, tags=["工单管理"])
async def assign_ticket(
    ticket_id: str,
    group_name: Optional[str] = Query(None, description="指定处理组名称，不传则自动分配"),
    auto_assign: bool = Query(True, description="是否自动分配")
):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    
    assigned_ticket = ticket_store.assign_ticket(
        ticket_id=ticket_id,
        group_name=group_name,
        auto_assign=auto_assign
    )
    
    if assigned_ticket is None:
        raise HTTPException(status_code=400, detail="分配失败，请检查处理组名称")
    
    return assigned_ticket


@app.post("/tickets/{ticket_id}/start", response_model=Ticket, tags=["工单管理"])
async def start_processing_ticket(ticket_id: str):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    
    started_ticket = ticket_store.start_processing(ticket_id)
    if started_ticket is None:
        raise HTTPException(
            status_code=400,
            detail=f"无法开始处理，当前状态 {ticket.status.value} 不允许流转"
        )
    
    return started_ticket


@app.post("/tickets/{ticket_id}/resolve", response_model=Ticket, tags=["工单管理"])
async def resolve_ticket(ticket_id: str):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    
    resolved_ticket = ticket_store.resolve_ticket(ticket_id)
    if resolved_ticket is None:
        raise HTTPException(
            status_code=400,
            detail=f"无法标记为已解决，当前状态 {ticket.status.value} 不允许流转"
        )
    
    return resolved_ticket


@app.post("/tickets/{ticket_id}/close", response_model=Ticket, tags=["工单管理"])
async def close_ticket(ticket_id: str):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    
    closed_ticket = ticket_store.close_ticket(ticket_id)
    if closed_ticket is None:
        raise HTTPException(
            status_code=400,
            detail=f"无法关闭工单，当前状态 {ticket.status.value} 不允许流转"
        )
    
    return closed_ticket


@app.get("/tickets/{ticket_id}/classification", tags=["分类引擎"])
async def get_ticket_classification(ticket_id: str):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    
    result, scores = classification_engine.classify_with_details(
        title=ticket.title,
        description=ticket.description
    )
    
    return {
        "ticket_id": ticket_id,
        "current_category": ticket.category,
        "classification_result": result,
        "category_scores": {k.value: v for k, v in scores.items()}
    }


@app.post("/classify/test", response_model=ClassificationResult, tags=["分类引擎"])
async def test_classification(
    title: str = Query(..., description="工单标题"),
    description: str = Query("", description="工单描述")
):
    result = classification_engine.classify(title=title, description=description)
    return result


@app.get("/process-groups", response_model=list[ProcessGroup], tags=["处理组管理"])
async def list_process_groups():
    return ticket_store.get_process_groups()


@app.get("/process-groups/{group_name}", response_model=ProcessGroup, tags=["处理组管理"])
async def get_process_group(group_name: str):
    group = ticket_store.get_process_group(group_name)
    if group is None:
        raise HTTPException(status_code=404, detail=f"处理组 {group_name} 不存在")
    return group


@app.get("/alerts", response_model=list[Alert], tags=["预警管理"])
async def list_alerts(
    is_resolved: Optional[bool] = Query(None, description="是否已解决过滤")
):
    if is_resolved is None:
        return alert_manager.get_all_alerts()
    elif is_resolved:
        return alert_manager.get_resolved_alerts()
    else:
        return alert_manager.get_active_alerts()


@app.get("/alerts/{alert_id}", response_model=Alert, tags=["预警管理"])
async def get_alert(alert_id: str):
    alert = alert_manager.get_alert(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail=f"预警 {alert_id} 不存在")
    return alert


@app.post("/alerts/{alert_id}/resolve", response_model=Alert, tags=["预警管理"])
async def resolve_alert(alert_id: str, resolve_data: AlertResolve):
    alert = alert_manager.get_alert(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail=f"预警 {alert_id} 不存在")
    
    resolved_alert = alert_manager.resolve_alert(alert_id, resolve_data.notes)
    return resolved_alert


@app.get("/tickets/{ticket_id}/alerts", response_model=list[Alert], tags=["预警管理"])
async def get_ticket_alerts(ticket_id: str):
    ticket = ticket_store.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"工单 {ticket_id} 不存在")
    
    return alert_manager.get_alerts_by_ticket(ticket_id)


@app.get("/statistics/overview", tags=["统计信息"])
async def get_statistics_overview():
    tickets = ticket_store.get_all_tickets()
    
    status_counts = {}
    category_counts = {}
    priority_counts = {}
    
    for ticket in tickets:
        status_counts[ticket.status.value] = status_counts.get(ticket.status.value, 0) + 1
        
        if ticket.category:
            category_counts[ticket.category.value] = category_counts.get(ticket.category.value, 0) + 1
        
        priority_counts[ticket.priority.value] = priority_counts.get(ticket.priority.value, 0) + 1
    
    alert_stats = alert_manager.get_alert_statistics()
    
    return {
        "tickets": {
            "total": len(tickets),
            "by_status": status_counts,
            "by_category": category_counts,
            "by_priority": priority_counts
        },
        "alerts": alert_stats
    }


@app.get("/config/keywords", tags=["系统配置"])
async def get_category_keywords():
    return {k.value: v for k, v in CATEGORY_KEYWORDS.items()}


@app.get("/config/status-transitions", tags=["系统配置"])
async def get_status_transitions():
    return {
        k.value: [s.value for s in v]
        for k, v in STATUS_TRANSITIONS.items()
    }


@app.get("/config/alert-rules", tags=["系统配置"])
async def get_alert_rules():
    return {
        k: {
            "description": v["description"],
            "categories": [c.value for c in v["categories"]],
            "priorities": [p.value for p in v["priorities"]]
        }
        for k, v in ALERT_RULES.items()
    }
