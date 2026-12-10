class AuthService:
    async def authenticate(self, token: str) -> dict:
        # TODO: implement JWT/OIDC integration.
        return {"user_id": "demo-user", "role": "listener"}
