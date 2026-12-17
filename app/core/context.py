from contextvars import ContextVar

business_process_id: ContextVar[str] = ContextVar("business_process_id", default="-")
