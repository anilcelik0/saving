from config import APP_SLUG

from .api_client import ApiClient, ApiError


class AuthService:
    def __init__(self, api: ApiClient):
        self.api = api

    async def login(self, identifier: str, password: str) -> dict:
        data = await self.api.post(
            "auth/login/",
            {"app": APP_SLUG, "identifier": identifier.strip(), "password": password},
            auth=False,
        )
        await self.api.tokens.save(data["access"], data["refresh"])
        return data["user"]

    async def register(self, **fields) -> dict:
        data = await self.api.post("auth/register/", {"app": APP_SLUG, **fields}, auth=False)
        await self.api.tokens.save(data["access"], data["refresh"])
        return data["user"]

    # ---- Google sign-in
    async def google_config(self) -> str:
        """The app's Google Web client id; "" when Google sign-in is off on the server."""
        data = await self.api.request("GET", "auth/google/config/", params={"app": APP_SLUG}, auth=False)
        return data.get("client_id") or ""

    async def google(self, id_token: str, accepted_documents: list | None = None, link: bool = False) -> dict:
        """Log in / create an account with a Google ID token; link=True adds Google to the signed-in account.
        409 consent_required: a new account, send again with the accepted document ids."""
        body = {"app": APP_SLUG, "id_token": id_token}
        if accepted_documents is not None:
            body["accepted_documents"] = accepted_documents
        data = await self.api.post("auth/google/", body, auth=link)
        await self.api.tokens.save(data["access"], data["refresh"])
        return data

    async def me(self) -> dict:
        return await self.api.get("auth/me/")

    # ---- account lifecycle (password re-entered; the server signs out every device)
    # (an account without a password confirms with a fresh Google ID token instead)
    async def deactivate(self, password: str = "", id_token: str = "") -> dict:
        return await self.api.post("auth/account/deactivate/", {"password": password, "id_token": id_token})

    async def request_deletion(self, password: str = "", id_token: str = "") -> dict:
        """Account is locked now and deleted after 30 days (user["delete_after"])."""
        return await self.api.post("auth/account/delete/", {"password": password, "id_token": id_token})

    async def reactivate(self) -> dict:
        """Reopen a frozen account / cancel a pending deletion."""
        return await self.api.post("auth/account/reactivate/", {})

    # ---- legal documents (privacy policy, KVKK notice) and the user's acceptances
    async def legal_documents(self) -> list:
        """Current documents (public; shown on the register screen)."""
        return await self.api.request("GET", f"legal/{APP_SLUG}/", auth=False)

    async def legal_document(self, kind: str) -> dict:
        """Current version with Markdown `body` (public)."""
        return await self.api.request("GET", f"legal/{APP_SLUG}/{kind}/", auth=False)

    async def consents(self) -> dict:
        """{"documents": [... accepted_version, accepted_at, is_accepted], "pending": [...]}"""
        return await self.api.get("auth/consents/")

    async def accept(self, document_ids: list[str]) -> dict:
        return await self.api.post("auth/consents/", {"documents": document_ids})

    async def update_me(self, **fields) -> dict:
        return await self.api.patch("auth/me/", fields)

    async def logout(self):
        refresh = self.api.tokens.refresh
        try:
            if refresh:
                await self.api.post("auth/logout/", {"refresh": refresh})
        except ApiError:
            pass  # logging out locally is enough if the server call fails
        finally:
            await self.api.tokens.clear()
