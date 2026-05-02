from datetime import datetime
from typing import Dict, List, Optional, TypeVar, Generic
import uuid

from config import (
    TicketStatus,
    TicketCategory,
    TicketPriority,
    SourceChannel,
    PROCESS_GROUPS
)
from models import (
    Ticket,
    TicketCreate,
    TicketUpdate,
    ProcessGroup,
    TicketQuery,
    PaginatedTickets
)
from classification_engine import classification_engine
from state_manager import state_manager, StateTransitionError
from alert_manager import alert_manager

T = TypeVar('T')


class TicketStore:
    def __init__(self):
        self.tickets: Dict[str, Ticket] = {}
        self.process_groups: Dict[str, ProcessGroup] = {}
        self._initialize_process_groups()

    def _generate_ticket_id(self) -> str:
        return f"TKT-{uuid.uuid4().hex[:12].upper()}"

    def _initialize_process_groups(self):
        for category, group_name in PROCESS_GROUPS.items():
            process_group = ProcessGroup(
                name=group_name,
                category=category,
                description=f"负责处理{category.value}类工单"
            )
            self.process_groups[group_name] = process_group

    def create_ticket(self, ticket_create: TicketCreate) -> Ticket:
        ticket_id = self._generate_ticket_id()
        now = datetime.now()
        
        classification_result = classification_engine.classify(
            title=ticket_create.title,
            description=ticket_create.description
        )
        
        ticket = Ticket(
            ticket_id=ticket_id,
            user_id=ticket_create.user_id,
            title=ticket_create.title,
            description=ticket_create.description,
            source_channel=ticket_create.source_channel,
            submitted_at=now,
            priority=ticket_create.priority,
            status=TicketStatus.PENDING,
            category=classification_result.category,
            assigned_group=None,
            assigned_at=None,
            resolved_at=None,
            closed_at=None,
            updated_at=now
        )
        
        self.tickets[ticket_id] = ticket
        
        alert_manager.process_ticket_alerts(
            ticket_id=ticket_id,
            category=ticket.category,
            priority=ticket.priority
        )
        
        return ticket

    def get_ticket(self, ticket_id: str) -> Optional[Ticket]:
        return self.tickets.get(ticket_id)

    def get_all_tickets(self) -> List[Ticket]:
        return list(self.tickets.values())

    def query_tickets(self, query: TicketQuery) -> PaginatedTickets:
        tickets = list(self.tickets.values())
        
        if query.user_id:
            tickets = [t for t in tickets if t.user_id == query.user_id]
        
        if query.status:
            tickets = [t for t in tickets if t.status == query.status]
        
        if query.category:
            tickets = [t for t in tickets if t.category == query.category]
        
        if query.priority:
            tickets = [t for t in tickets if t.priority == query.priority]
        
        if query.assigned_group:
            tickets = [t for t in tickets if t.assigned_group == query.assigned_group]
        
        tickets = sorted(tickets, key=lambda x: x.submitted_at, reverse=True)
        
        total = len(tickets)
        start = query.offset
        end = start + query.limit
        paginated_tickets = tickets[start:end]
        
        return PaginatedTickets(
            total=total,
            limit=query.limit,
            offset=query.offset,
            tickets=paginated_tickets
        )

    def update_ticket(
        self,
        ticket_id: str,
        ticket_update: TicketUpdate
    ) -> Optional[Ticket]:
        ticket = self.get_ticket(ticket_id)
        
        if ticket is None:
            return None
        
        if ticket_update.title is not None:
            ticket.title = ticket_update.title
        
        if ticket_update.description is not None:
            ticket.description = ticket_update.description
            
            classification_result = classification_engine.classify(
                title=ticket.title,
                description=ticket.description
            )
            ticket.category = classification_result.category
        
        if ticket_update.priority is not None:
            ticket.priority = ticket_update.priority
        
        if ticket_update.status is not None:
            try:
                state_manager.validate_transition(ticket.status, ticket_update.status)
                self._handle_status_change(ticket, ticket_update.status)
            except StateTransitionError:
                raise
        
        ticket.updated_at = datetime.now()
        
        if ticket_update.priority is not None or ticket_update.description is not None:
            alert_manager.process_ticket_alerts(
                ticket_id=ticket_id,
                category=ticket.category,
                priority=ticket.priority
            )
        
        return ticket

    def _handle_status_change(
        self,
        ticket: Ticket,
        new_status: TicketStatus
    ):
        ticket.status = new_status
        now = datetime.now()
        
        if new_status == TicketStatus.ASSIGNED and ticket.assigned_at is None:
            ticket.assigned_at = now
        elif new_status == TicketStatus.RESOLVED:
            ticket.resolved_at = now
        elif new_status == TicketStatus.CLOSED:
            ticket.closed_at = now
            
            alert_manager.resolve_alerts_by_ticket(ticket.ticket_id)

    def assign_ticket(
        self,
        ticket_id: str,
        group_name: Optional[str] = None,
        auto_assign: bool = True
    ) -> Optional[Ticket]:
        ticket = self.get_ticket(ticket_id)
        
        if ticket is None:
            return None
        
        if auto_assign and group_name is None and ticket.category is not None:
            group_name = PROCESS_GROUPS.get(ticket.category, PROCESS_GROUPS[TicketCategory.OTHER])
        
        if group_name is None:
            group_name = PROCESS_GROUPS[TicketCategory.OTHER]
        
        if group_name not in self.process_groups:
            return None
        
        ticket.assigned_group = group_name
        
        try:
            state_manager.validate_transition(ticket.status, TicketStatus.ASSIGNED)
            self._handle_status_change(ticket, TicketStatus.ASSIGNED)
        except StateTransitionError:
            pass
        
        ticket.updated_at = datetime.now()
        
        return ticket

    def start_processing(self, ticket_id: str) -> Optional[Ticket]:
        ticket = self.get_ticket(ticket_id)
        
        if ticket is None:
            return None
        
        try:
            state_manager.validate_transition(ticket.status, TicketStatus.PROCESSING)
            self._handle_status_change(ticket, TicketStatus.PROCESSING)
            ticket.updated_at = datetime.now()
            return ticket
        except StateTransitionError:
            return None

    def resolve_ticket(self, ticket_id: str) -> Optional[Ticket]:
        ticket = self.get_ticket(ticket_id)
        
        if ticket is None:
            return None
        
        try:
            state_manager.validate_transition(ticket.status, TicketStatus.RESOLVED)
            self._handle_status_change(ticket, TicketStatus.RESOLVED)
            ticket.updated_at = datetime.now()
            return ticket
        except StateTransitionError:
            return None

    def close_ticket(self, ticket_id: str) -> Optional[Ticket]:
        ticket = self.get_ticket(ticket_id)
        
        if ticket is None:
            return None
        
        try:
            state_manager.validate_transition(ticket.status, TicketStatus.CLOSED)
            self._handle_status_change(ticket, TicketStatus.CLOSED)
            ticket.updated_at = datetime.now()
            return ticket
        except StateTransitionError:
            return None

    def get_process_groups(self) -> List[ProcessGroup]:
        return list(self.process_groups.values())

    def get_process_group(self, group_name: str) -> Optional[ProcessGroup]:
        return self.process_groups.get(group_name)


ticket_store = TicketStore()
