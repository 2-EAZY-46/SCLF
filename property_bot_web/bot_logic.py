from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
import uuid


# ---------- Simple data models ----------

def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:6]}"


@dataclass
class Person:
    id: str
    name: str


@dataclass
class Tenancy:
    id: str
    tenant: Person
    property_address: str
    rent_amount: float          # e.g. 520.0
    rent_frequency: str         # "weekly", "fortnightly", "monthly"
    rent_balance: float         # positive = tenant owes money
    days_in_arrears: int        # how many days behind
    next_inspection: Optional[str] = None  # simple string for now


@dataclass
class Ticket:
    id: str
    tenancy: Tenancy
    description: str
    room: Optional[str]
    category: Optional[str]
    urgency: int                # 1–3
    priority: str               # "normal" or "emergency"
    created_at: datetime = field(default_factory=datetime.utcnow)


# In-memory "database"
tickets: List[Ticket] = []


# Fake tenant + tenancy for now
tenant = Person(id="tenant_1", name="Alex Tenant")
tenancy = Tenancy(
    id="ten_1",
    tenant=tenant,
    property_address="1 Sample Street, Exampleville",
    rent_amount=520.0,
    rent_frequency="weekly",
    rent_balance=260.0,   # example: they owe half a week
    days_in_arrears=5,    # example: 5 days behind
    next_inspection="Thursday 12 December at 10:30am",
)


# ---------- Conversation state for maintenance ----------

STATE_IDLE = "idle"
STATE_MAINT_ROOM = "maint_room"
STATE_MAINT_CATEGORY = "maint_category"
STATE_MAINT_URGENCY = "maint_urgency"

conversation_state: str = STATE_IDLE
pending_issue: dict | None = None  # holds description/room/category/urgency


# ---------- Maintenance logic ----------

EMERGENCY_KEYWORDS = [
    "gas",
    "no power",
    "no electricity",
    "burst",
    "flood",
    "fire",
    "smoke",
    "sparking",
]

MAINTENANCE_WORDS = [
    "broken",
    "break",
    "leak",
    "leaking",
    "not working",
    "repair",
    "fix",
    "dripping",
    "cracked",
    "blocked",
    "no hot water",
    "no water",
]


def is_emergency(text: str) -> bool:
    lower = text.lower()
    return any(keyword in lower for keyword in EMERGENCY_KEYWORDS)


def looks_like_maintenance(text: str) -> bool:
    lower = text.lower()
    return any(word in lower for word in MAINTENANCE_WORDS)


def start_maintenance_flow(message: str) -> str:
    """Start a multi-step maintenance collection flow."""
    global conversation_state, pending_issue

    priority = "emergency" if is_emergency(message) else "normal"

    pending_issue = {
        "description": message,
        "room": None,
        "category": None,
        "urgency": None,
        "priority": priority,
    }
    conversation_state = STATE_MAINT_ROOM

    safety_message = ""
    if priority == "emergency":
        safety_message = (
            "⚠ This sounds urgent.\n"
            "If it is safe, turn off power or water to the area.\n"
            "If anyone is in danger, call emergency services now.\n\n"
        )

    return (
        f"{safety_message}"
        "Okay, I’ll log a maintenance request for you.\n"
        "First, which room is this in?\n"
        "For example: kitchen, bathroom, bedroom, laundry, outside."
    )


def continue_maintenance_flow(user_text: str) -> str:
    """Handle follow-up answers for maintenance (room, category, urgency)."""
    global conversation_state, pending_issue

    if pending_issue is None:
        conversation_state = STATE_IDLE
        return "Let’s start again. Please describe what is broken or needs repair."

    lower = user_text.strip().lower()

    # Allow cancel at any stage
    if lower in ("cancel", "stop", "never mind", "nevermind"):
        pending_issue = None
        conversation_state = STATE_IDLE
        return "Okay, I’ve cancelled that maintenance request."

    # Step 1: room
    if conversation_state == STATE_MAINT_ROOM:
        pending_issue["room"] = user_text.strip()
        conversation_state = STATE_MAINT_CATEGORY
        return (
            f"Got it: room set to '{pending_issue['room']}'.\n"
            "What type of issue is this?\n"
            "For example: plumbing, electrical, appliance, door/window, other."
        )

    # Step 2: category
    if conversation_state == STATE_MAINT_CATEGORY:
        cat = classify_category(lower)
        pending_issue["category"] = cat
        conversation_state = STATE_MAINT_URGENCY
        return (
            f"Thanks, I’ll treat this as '{cat}'.\n"
            "On a scale of 1–3, how urgent is this?\n"
            "1 = low, 2 = normal, 3 = very urgent (but not life threatening)."
        )

    # Step 3: urgency
    if conversation_state == STATE_MAINT_URGENCY:
        try:
            urgency = int(lower)
        except ValueError:
            return "Please reply with 1, 2, or 3 for urgency."

        if urgency not in (1, 2, 3):
            return "Urgency should be 1, 2, or 3."

        pending_issue["urgency"] = urgency

        # Create ticket and reset state
        ticket = create_ticket_from_pending()
        summary = (
            "I’ve logged your maintenance request with the following details:\n"
            f"- Ticket ID: {ticket.id}\n"
            f"- Description: {ticket.description}\n"
            f"- Room: {ticket.room}\n"
            f"- Category: {ticket.category}\n"
            f"- Urgency: {ticket.urgency}\n"
            f"- Priority: {ticket.priority}\n"
            f"- Address: {tenancy.property_address}\n\n"
            "Our team will review this and be in touch about access and timing."
        )

        pending_issue = None
        conversation_state = STATE_IDLE
        return summary

    # Fallback
    conversation_state = STATE_IDLE
    pending_issue = None
    return "Something went wrong in that flow. Please describe the problem again."


def classify_category(lower: str) -> str:
    if any(word in lower for word in ["tap", "leak", "toilet", "shower", "sink", "pipe", "water"]):
        return "plumbing"
    if any(word in lower for word in ["light", "power", "switch", "socket", "electrical"]):
        return "electrical"
    if any(word in lower for word in ["oven", "stove", "cooktop", "dishwasher", "appliance", "fridge"]):
        return "appliance"
    if any(word in lower for word in ["door", "window", "lock", "handle"]):
        return "door/window"
    return "other"


def create_ticket_from_pending() -> Ticket:
    if pending_issue is None:
        raise RuntimeError("No pending issue to create ticket from")

    priority = pending_issue.get("priority", "normal")
    urgency = pending_issue.get("urgency") or 2

    ticket = Ticket(
        id=new_id("ticket"),
        tenancy=tenancy,
        description=pending_issue.get("description", ""),
        room=pending_issue.get("room"),
        category=pending_issue.get("category"),
        urgency=urgency,
        priority=priority,
    )
    tickets.append(ticket)
    return ticket


def list_tickets_for_tenant() -> str:
    tenant_tickets = [t for t in tickets if t.tenancy.id == tenancy.id]

    if not tenant_tickets:
        return "You have no maintenance tickets recorded yet."

    lines = []
    for t in tenant_tickets:
        created = t.created_at.strftime("%Y-%m-%d %H:%M")
        lines.append(
            f"{t.id} | {created} | {t.priority.upper()} | "
            f"{t.category or 'general'} | {t.room or 'unspecified'} | {t.description}"
        )

    header = "Here are your maintenance tickets:\n"
    return header + "\n".join(lines)


# ---------- Rent / arrears logic (tenant view) ----------

def rent_status_message() -> str:
    amount = tenancy.rent_amount
    freq = tenancy.rent_frequency
    balance = tenancy.rent_balance
    days = tenancy.days_in_arrears

    base = (
        f"Rent for {tenancy.property_address} is "
        f"${amount:.2f} {freq}.\n"
    )

    # Up to date or in credit
    if days <= 0 or balance <= 0:
        return base + "Your rent is currently up to date."

    # 1–3 days overdue
    if 1 <= days <= 3:
        return (
            base +
            f"You are {days} day(s) behind on rent, "
            f"with an outstanding balance of ${balance:.2f}.\n"
            "Please make payment as soon as you can."
        )

    # 4–14 days overdue
    if 4 <= days <= 14:
        return (
            base +
            f"Your rent is {days} days overdue, "
            f"with an outstanding balance of ${balance:.2f}.\n"
            "Please pay now or contact us to discuss your situation."
        )

    # More than 14 days overdue
    return (
        base +
        f"Your rent is {days} days overdue, "
        f"with an outstanding balance of ${balance:.2f}.\n"
        "I recommend you contact your property manager urgently to make a plan."
    )


# ---------- Inspection logic ----------

def inspection_message() -> str:
    if not tenancy.next_inspection:
        return (
            "There is no upcoming inspection booked for your tenancy at the moment.\n"
            "If you think this is incorrect, please contact your property manager."
        )

    return (
        f"Your next inspection for {tenancy.property_address} is booked for:\n"
        f"{tenancy.next_inspection}\n\n"
        "To prepare, please:\n"
        "- Ensure all rooms are reasonably tidy.\n"
        "- Report any maintenance issues so we can note them.\n"
        "- Secure any pets or let us know if there are special instructions."
    )


# ---------- Owner / landlord views ----------

def owner_rent_summary() -> str:
    amount = tenancy.rent_amount
    freq = tenancy.rent_frequency
    balance = tenancy.rent_balance
    days = tenancy.days_in_arrears

    base = (
        f"Owner rent view for {tenancy.property_address}.\n"
        f"Tenant: {tenancy.tenant.name}\n"
        f"Agreed rent: ${amount:.2f} {freq}.\n"
    )

    if days <= 0 or balance <= 0:
        return base + "Rent is currently up to date, with no outstanding balance."

    return (
        base +
        f"Current arrears: ${balance:.2f}, {days} day(s) behind.\n"
        "You may wish to follow up about payment or a payment plan."
    )


def owner_maintenance_overview() -> str:
    tenant_tickets = [t for t in tickets if t.tenancy.id == tenancy.id]
    count = len(tenant_tickets)
    emergencies = sum(1 for t in tenant_tickets if t.priority == "emergency")

    if count == 0:
        line = "There are no recorded maintenance tickets for this tenancy."
    else:
        line = (
            f"There are {count} maintenance ticket(s) on record "
            f"for this tenancy, including {emergencies} marked as emergency."
        )

    if count > 0:
        latest = sorted(tenant_tickets, key=lambda t: t.created_at, reverse=True)[0]
        latest_line = (
            f"Most recent ticket:\n"
            f"- {latest.id} | {latest.category or 'general'} | "
            f"{latest.room or 'unspecified'} | {latest.description}"
        )
    else:
        latest_line = ""

    return (
        f"Owner maintenance view for {tenancy.property_address}.\n"
        f"Tenant: {tenancy.tenant.name}\n"
        f"{line}\n\n"
        f"{latest_line}"
    )


def owner_summary_message() -> str:
    """Short combined overview for an owner."""
    amount = tenancy.rent_amount
    freq = tenancy.rent_frequency
    balance = tenancy.rent_balance
    days = tenancy.days_in_arrears

    tenant_tickets = [t for t in tickets if t.tenancy.id == tenancy.id]
    count = len(tenant_tickets)
    emergencies = sum(1 for t in tenant_tickets if t.priority == "emergency")

    rent_line = (
        "Rent up to date."
        if days <= 0 or balance <= 0
        else f"Rent in arrears: ${balance:.2f}, {days} day(s) behind."
    )

    maint_line = (
        "No current maintenance tickets."
        if count == 0
        else f"{count} ticket(s) on record, {emergencies} marked as emergency."
    )

    return (
        f"Owner summary for {tenancy.property_address}.\n"
        f"Tenant: {tenancy.tenant.name}\n"
        f"Rent: ${amount:.2f} {freq}. {rent_line}\n"
        f"Maintenance: {maint_line}\n"
        f"Next inspection: {tenancy.next_inspection or 'none booked.'}"
    )


def owner_help_text() -> str:
    return (
        "Owner commands:\n"
        "- 'owner summary' → brief combined view of rent and maintenance.\n"
        "- 'owner rent' → detailed rent / arrears view.\n"
        "- 'owner maintenance' → overview of maintenance tickets.\n"
    )


# ---------- Help text (tenant) ----------

def help_text() -> str:
    return (
        "I am your virtual property assistant.\n"
        "Tenant commands:\n"
        "- Describe a problem to start a maintenance request.\n"
        "  Example: 'My oven is broken and smells like gas'\n"
        "- During a maintenance request you can type 'cancel' to stop.\n"
        "- Type 'tickets' to see your maintenance history.\n"
        "- Type 'rent' to see your rent status.\n"
        "- Type 'inspection' to see your next inspection.\n\n"
        + owner_help_text()
        + "Type 'help' at any time to see this again."
    )


# ---------- Main entry point for the web app ----------

def get_bot_response(user_text: str) -> str:
    """
    Main entry point for the web app.
    Takes user text, returns bot reply as plain text.
    """
    global conversation_state

    text = user_text.strip()
    if not text:
        return "Please type a message."

    lower = text.lower()

    # If we are in the middle of a maintenance flow, keep going,
    # unless the user clearly asks for help.
    if conversation_state != STATE_IDLE:
        if lower in ("help", "?"):
            return (
                help_text() +
                "\n\nWe are currently in the middle of a maintenance request. "
                "Please answer the last question, or type 'cancel' to stop."
            )
        return continue_maintenance_flow(text)

    # Not in a flow → handle commands / intents

    # Help
    if lower in ("help", "?"):
        return help_text()

    # Owner / landlord commands
    if "owner" in lower or "landlord" in lower:
        if "summary" in lower:
            return owner_summary_message()
        if "rent" in lower:
            return owner_rent_summary()
        if "maintenance" in lower or "repairs" in lower:
            return owner_maintenance_overview()
        # fallback owner help
        return owner_help_text()

    # Maintenance history (tenant)
    if lower == "tickets":
        return list_tickets_for_tenant()

    # Rent status (tenant)
    if lower.startswith("rent"):
        return rent_status_message()

    # Inspection info (tenant)
    if "inspection" in lower:
        return inspection_message()

    # If it looks like maintenance, start the guided flow
    if looks_like_maintenance(text):
        return start_maintenance_flow(text)

    # Fallback
    return (
        "I’m not sure what you need yet.\n"
        "You can describe a maintenance issue, or type 'help', 'rent', "
        "'tickets', 'inspection', or an owner command like 'owner summary'."
    )
