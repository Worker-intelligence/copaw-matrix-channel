# -*- coding: utf-8 -*-
from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from nio import AsyncClient, MatrixRoom, RoomMessageText, RoomMessageImage, LoginError

from agentscope_runtime.engine.schemas.agent_schemas import (
    TextContent,
    ImageContent,
    ContentType,
)
from copaw.app.channels.base import BaseChannel, ProcessHandler, OnReplySent

logger = logging.getLogger(__name__)


class MatrixChannel(BaseChannel):
    """Matrix channel using new framework (queue-based)."""

    channel = "matrix"
    uses_manager_queue = True

    def __init__(
        self,
        process: ProcessHandler,
        enabled: bool,
        homeserver: str,
        user_id: str,
        access_token: str = "",
        password: str = "",
        device_id: str = "CoPawMatrix001",
        bot_prefix: str = "",
        allowed_room_ids: list[str] = None,
        sync_timeout: int = 30000,
        on_reply_sent: OnReplySent = None,
        show_tool_details: bool = True,
        filter_tool_messages: bool = False,
        filter_thinking: bool = False,
    ):
        super().__init__(
            process=process,
            on_reply_sent=on_reply_sent,
            show_tool_details=show_tool_details,
            filter_tool_messages=filter_tool_messages,
            filter_thinking=filter_thinking,
        )
        self.enabled = enabled
        self.homeserver = homeserver
        self.user_id = user_id
        self.access_token = access_token
        self.password = password
        self.device_id = device_id
        self.bot_prefix = bot_prefix
        self.allowed_room_ids = allowed_room_ids or []
        self.sync_timeout = sync_timeout
        self._client: Optional[AsyncClient] = None
        self._task: Optional[asyncio.Task] = None

    def _ensure_client(self) -> AsyncClient:
        """Initialize Matrix client if not already."""
        if self._client is None:
            self._client = AsyncClient(
                homeserver=self.homeserver,
                user=self.user_id,
                device_id=self.device_id,
            )
            if self.access_token:
                self._client.access_token = self.access_token
        return self._client

    async def _login_with_password(self) -> None:
        """Perform password login."""
        client = self._ensure_client()
        try:
            response = await client.login(
                password=self.password,
                device_name="CoPaw Matrix Bot",
            )
            self.access_token = response.access_token
            client.access_token = response.access_token
            # 同步更新 user_id，确保与实际登录用户一致（处理 domain 差异）
            if client.user_id and client.user_id != self.user_id:
                logger.info(
                    f"Matrix user_id updated: {self.user_id} -> {client.user_id}"
                )
                self.user_id = client.user_id
            logger.info("Matrix channel login successful")
        except LoginError as e:
            logger.error(f"Matrix channel login failed: {e}")
            raise

    def _register_event_handlers(self) -> None:
        """Set up Matrix event callbacks."""
        client = self._client
        if not client:
            return

        async def handle_text_msg(room: MatrixRoom, event: RoomMessageText):
            # 过滤自己发送的消息：提取 localpart 比较，忽略 domain 差异
            event_local = (
                event.sender.split(":", 1)[0] if ":" in event.sender else event.sender
            )
            self_local = (
                self.user_id.split(":", 1)[0] if ":" in self.user_id else self.user_id
            )
            logger.info(
                f"MATRIX DEBUG: event.sender={event.sender}, self.user_id={self.user_id}, event_local={event_local}, self_local={self_local}, match={event_local == self_local}"
            )
            if event_local == self_local:
                logger.info(f"MATRIX: IGNORING own message from {event.sender}")
                return
            if self.allowed_room_ids and room.room_id not in self.allowed_room_ids:
                return
            content_parts = [TextContent(type=ContentType.TEXT, text=event.body)]
            meta = {"room_id": room.room_id, "sender": event.sender}
            native = {
                "channel_id": self.channel,
                "sender_id": event.sender,
                "content_parts": content_parts,
                "meta": meta,
            }
            if self._enqueue is not None:
                self._enqueue(native)
            else:
                logger.warning("matrix: _enqueue not set, message dropped")

        async def handle_image_msg(room: MatrixRoom, event: RoomMessageImage):
            # 过滤自己发送的消息：提取 localpart 比较，忽略 domain 差异
            event_local = (
                event.sender.split(":", 1)[0] if ":" in event.sender else event.sender
            )
            self_local = (
                self.user_id.split(":", 1)[0] if ":" in self.user_id else self.user_id
            )
            logger.info(
                f"MATRIX IMG DEBUG: event.sender={event.sender}, self.user_id={self.user_id}, event_local={event_local}, self_local={self_local}, match={event_local == self_local}"
            )
            if event_local == self_local:
                logger.info(f"MATRIX: IGNORING own image from {event.sender}")
                return
            if self.allowed_room_ids and room.room_id not in self.allowed_room_ids:
                return
            url = event.url or ""
            content_parts = [ImageContent(type=ContentType.IMAGE, image_url=url)]
            meta = {"room_id": room.room_id, "sender": event.sender}
            native = {
                "channel_id": self.channel,
                "sender_id": event.sender,
                "content_parts": content_parts,
                "meta": meta,
            }
            if self._enqueue is not None:
                self._enqueue(native)
            else:
                logger.warning("matrix: _enqueue not set, message dropped")

        client.add_event_callback(handle_text_msg, RoomMessageText)
        client.add_event_callback(handle_image_msg, RoomMessageImage)

    @classmethod
    def from_env(
        cls,
        process: ProcessHandler,
        on_reply_sent: OnReplySent = None,
    ) -> "MatrixChannel":
        import os

        return cls(
            process=process,
            enabled=os.getenv("MATRIX_CHANNEL_ENABLED", "0") == "1",
            homeserver=os.getenv("MATRIX_HOMESERVER", ""),
            user_id=os.getenv("MATRIX_USER_ID", ""),
            access_token=os.getenv("MATRIX_ACCESS_TOKEN", ""),
            password=os.getenv("MATRIX_PASSWORD", ""),
            device_id=os.getenv("MATRIX_DEVICE_ID", "CoPawMatrix001"),
            bot_prefix=os.getenv("MATRIX_BOT_PREFIX", ""),
            allowed_room_ids=os.getenv("MATRIX_ALLOWED_ROOM_IDS", "").split(",")
            if os.getenv("MATRIX_ALLOWED_ROOM_IDS")
            else [],
            sync_timeout=int(os.getenv("MATRIX_SYNC_TIMEOUT", "30000")),
            on_reply_sent=on_reply_sent,
        )

    @classmethod
    def from_config(
        cls,
        process: ProcessHandler,
        config: Any,
        on_reply_sent: OnReplySent = None,
        show_tool_details: bool = True,
        filter_tool_messages: bool = False,
        filter_thinking: bool = False,
    ) -> "MatrixChannel":
        if hasattr(config, "enabled"):
            enabled = bool(config.enabled)
            homeserver = config.homeserver or ""
            user_id = config.user_id or ""
            access_token = getattr(config, "access_token", "") or ""
            password = getattr(config, "password", "") or ""
            device_id = (
                getattr(config, "device_id", "CoPawMatrix001") or "CoPawMatrix001"
            )
            bot_prefix = getattr(config, "bot_prefix", "") or ""
            allowed_room_ids = getattr(config, "allowed_room_ids", []) or []
            sync_timeout = getattr(config, "sync_timeout", 30000)
        else:
            enabled = bool(config.get("enabled", False))
            homeserver = config.get("homeserver", "")
            user_id = config.get("user_id", "")
            access_token = config.get("access_token", "")
            password = config.get("password", "")
            device_id = config.get("device_id", "CoPawMatrix001")
            bot_prefix = config.get("bot_prefix", "")
            allowed_room_ids = config.get("allowed_room_ids", [])
            sync_timeout = config.get("sync_timeout", 30000)

        return cls(
            process=process,
            enabled=enabled,
            homeserver=homeserver,
            user_id=user_id,
            access_token=access_token,
            password=password,
            device_id=device_id,
            bot_prefix=bot_prefix,
            allowed_room_ids=allowed_room_ids,
            sync_timeout=sync_timeout,
            on_reply_sent=on_reply_sent,
            show_tool_details=show_tool_details,
            filter_tool_messages=filter_tool_messages,
            filter_thinking=filter_thinking,
        )

    def build_agent_request_from_native(self, native_payload: Any) -> Any:
        """Convert native dict payload to AgentRequest."""
        payload = native_payload if isinstance(native_payload, dict) else {}
        channel_id = payload.get("channel_id") or self.channel
        sender_id = payload.get("sender_id") or ""
        content_parts = payload.get("content_parts") or []
        meta = payload.get("meta") or {}
        session_id = self.resolve_session_id(sender_id, meta)
        user_id = meta.get("user_id") or sender_id
        request = self.build_agent_request_from_user_content(
            channel_id=channel_id,
            sender_id=sender_id,
            session_id=session_id,
            content_parts=content_parts,
            channel_meta=meta,
        )
        request.user_id = user_id
        request.channel_meta = meta
        return request

    def resolve_session_id(
        self,
        sender_id: str,
        channel_meta: Optional[dict] = None,
    ) -> str:
        """Session by room (channel) or DM user."""
        meta = channel_meta or {}
        room_id = meta.get("room_id")
        if room_id:
            return f"matrix:{room_id}"
        return f"matrix:{sender_id}"

    def get_to_handle_from_request(self, request: Any) -> str:
        """Send target is room_id from meta or session_id."""
        meta = getattr(request, "channel_meta", None) or {}
        room_id = meta.get("room_id")
        if room_id:
            return str(room_id)
        sid = getattr(request, "session_id", "")
        if sid.startswith("matrix:"):
            return sid.split(":", 1)[-1]
        return getattr(request, "user_id", "") or ""

    async def start(self) -> None:
        """Start Matrix client and sync loop."""
        logger.info("MATRIX START: checking enabled flag")
        if not self.enabled:
            logger.debug("matrix: start skipped (disabled)")
            return
        if self._task and not self._task.done():
            logger.warning("matrix: already running")
            return
        logger.info(
            f"MATRIX START: initializing client (user_id={self.user_id}, homeserver={self.homeserver})"
        )
        client = self._ensure_client()
        logger.info("MATRIX: client initialized")
        if not self.access_token and self.password:
            logger.info("MATRIX: no access token, performing password login")
            await self._login_with_password()
        logger.info(
            f"MATRIX AFTER LOGIN: user_id={self.user_id}, access_token_present={bool(self.access_token)}"
        )
        logger.info("MATRIX: registering event handlers")
        self._register_event_handlers()
        logger.info("MATRIX EVENT HANDLERS REGISTERED (text + image callbacks)")
        logger.info("matrix: starting sync_forever task")
        self._task = asyncio.create_task(
            self._run_sync(client),
            name="matrix_sync",
        )
        logger.info("MATRIX SYNC TASK CREATED - listening for events")

    async def _run_sync(self, client: AsyncClient) -> None:
        """Run sync_forever loop."""
        logger.info("MATRIX SYNC LOOP STARTED - waiting for Matrix events...")
        try:
            await client.sync_forever(timeout=self.sync_timeout)
        except asyncio.CancelledError:
            logger.debug("matrix: sync cancelled")
            raise
        except Exception:
            logger.exception("matrix: sync error")
            raise

    async def stop(self) -> None:
        """Stop Matrix sync and close client."""
        if not self.enabled:
            return
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await asyncio.wait_for(self._task, timeout=5)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass
            self._task = None
        if self._client:
            try:
                await self._client.close()
            except Exception:
                logger.exception("matrix: error closing client")
            finally:
                self._client = None

    async def send(
        self,
        to_handle: str,
        text: str,
        meta: Optional[dict] = None,
    ) -> None:
        """Send text message to Matrix room (to_handle = room_id)."""
        if not self.enabled:
            return
        client = self._client
        if not client or not client.access_token:
            logger.error("matrix: client not ready or not authenticated")
            return
        room_id = to_handle or (meta.get("room_id") if meta else None)
        if not room_id:
            logger.warning("matrix: send: no room_id")
            return
        try:
            await client.room_send(
                room_id=room_id,
                message_type="m.room.message",
                content={"msgtype": "m.text", "body": text},
            )
            logger.info(f"matrix: message sent to {room_id}")
        except Exception:
            logger.exception("matrix: send failed")

    def to_handle_from_target(self, *, user_id: str, session_id: str) -> str:
        """Cron dispatch: extract room_id from session_id."""
        if session_id.startswith("matrix:"):
            return session_id.split(":", 1)[-1]
        return user_id
