from dataclasses import dataclass

@dataclass(frozen=True)
class CurrentUser:
    id: str
    role: str = "listener"

async def get_current_user() -> CurrentUser:
    # TODO: replace with JWT/session validation.
    return CurrentUser(id="demo-user", role="listener")
