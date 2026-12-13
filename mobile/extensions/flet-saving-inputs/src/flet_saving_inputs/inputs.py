"""
Two Flet services backed by Flutter plugins (Dart side in src/flutter/flet_saving_inputs):
- SpeechInput: the phone's own speech recognition (speech_to_text); audio never leaves the device here.
- ImageCapture: a photo from the camera or the gallery (image_picker), resized on the phone; returns a file path.
- GoogleAuth: Google ID tokens through Android's Credential Manager (google_sign_in), checked by the server.
"""

from dataclasses import dataclass
from typing import Optional

import flet as ft
from flet.controls.base_control import control
from flet.controls.services.service import Service


@dataclass
class SpeechResultEvent(ft.Event["SpeechInput"]):
    text: str
    """Words recognized so far (partial) or the final text."""

    final: bool
    """True once recognition of this utterance is complete."""


@dataclass
class SpeechStatusEvent(ft.Event["SpeechInput"]):
    status: str
    """listening | notListening | done | error"""

    error: Optional[str] = None
    """Platform error code when status is "error", e.g. error_no_match, error_speech_timeout."""


@control("SpeechInput")
class SpeechInput(Service):
    on_result: Optional[ft.EventHandler[SpeechResultEvent]] = None
    on_status: Optional[ft.EventHandler[SpeechStatusEvent]] = None

    async def initialize(self) -> bool:
        """Asks for the microphone permission (first time) and checks a recognizer exists. False = not available."""
        return bool(await self._invoke_method("initialize", timeout=60))

    async def listen(self, locale_id: str = "tr_TR", listen_seconds: int = 60, pause_seconds: int = 4) -> bool:
        """Starts listening; results arrive as on_result events. False = speech recognition not available."""
        return bool(await self._invoke_method(
            "listen", {"locale_id": locale_id, "listen_seconds": listen_seconds, "pause_seconds": pause_seconds},
            timeout=60))

    async def stop(self) -> None:
        """Stops listening; the last result is delivered as final."""
        await self._invoke_method("stop")

    async def cancel(self) -> None:
        """Stops listening without a final result."""
        await self._invoke_method("cancel")


@control("ImageCapture")
class ImageCapture(Service):
    async def pick(self, source: str = "camera", max_width: int = 1600, quality: int = 80) -> Optional[str]:
        """
        Takes a photo (source="camera") or picks one (source="gallery"); JPEG resized to max_width.
        Returns the local file path, None if the user cancelled.
        """
        return await self._invoke_method(
            "pick", {"source": source, "max_width": max_width, "quality": quality}, timeout=600)


@control("GoogleAuth")
class GoogleAuth(Service):
    async def quiet(self, server_client_id: str) -> Optional[str]:
        """A returning user's ID token without a tap; None when there is nothing to offer."""
        return await self._invoke_method("quiet", {"server_client_id": server_client_id}, timeout=60)

    async def pick(self, server_client_id: str) -> dict:
        """The account picker: {"token": ...} | {"cancelled": True} | {"error": code, "message": ...}."""
        return await self._invoke_method("pick", {"server_client_id": server_client_id}, timeout=300)

    async def sign_out(self, server_client_id: Optional[str] = None) -> None:
        """After logout / deletion: the next sign-in shows the picker again."""
        await self._invoke_method("sign_out", {"server_client_id": server_client_id}, timeout=30)


@control("Store")
class Store(Service):
    """Google Play subscriptions through RevenueCat (api_key = RevenueCat public SDK key, user_id = server user id)."""

    async def plans(self, api_key: str, user_id: str) -> dict:
        """{"monthly": {"price": ...}, "annual": {"price": ...}}; a plan is missing when not set up."""
        return await self._invoke_method("plans", {"api_key": api_key, "user_id": user_id}, timeout=60) or {}

    async def buy(self, api_key: str, user_id: str, plan: str) -> dict:
        """plan = "monthly" | "annual" -> {"ok": True} | {"cancelled": True} | {"error": code, "message": ...}."""
        return await self._invoke_method("buy", {"api_key": api_key, "user_id": user_id, "plan": plan},
                                         timeout=600) or {}

    async def restore(self, api_key: str, user_id: str) -> dict:
        """{"plus": bool} | {"error": ...}."""
        return await self._invoke_method("restore", {"api_key": api_key, "user_id": user_id}, timeout=120) or {}
