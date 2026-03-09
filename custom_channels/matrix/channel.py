# RZ|# -*- coding: utf-8 -*-
# ZW|"""Matrix channel: Bot using matrix-nio SDK; receive/send via room_id."""
# HW|
# BT|from __future__ import annotations
# NK|
# NW|import asyncio
# VB|import logging
# YB|from pathlib import Path
# SK|from typing import Any, Optional
# WQ|
# ZK|from agentscope_runtime.engine.schemas.agent_schemas import (
# YH|    TextContent,
# TK|    ImageContent,
# JZ|    ContentType,
# VP|)
# XX|
# NS|from copaw.app.channels.base import (
# JP|    BaseChannel,
# YK|    OnReplySent,
# NW|    ProcessHandler,
# QS|    OutgoingContentPart,
# NV|)
# TQ|
# XW|logger = logging.getLogger(__name__)
# JH|
# _DEFAULT_MEDIA_DIR = Path("~/.copaw/media/matrix").expanduser()
# HQ|
# XZ|class MatrixChannel(BaseChannel):
# WZ|    """Matrix channel: matrix-nio async SDK; session_id = matrix:{room_id}."""
# SZ|
# NZ|    channel = "matrix"
# QT|    uses_manager_queue = True
# WV|
# PH|    def __init__(
# HK|        self,
# SK|        process: ProcessHandler,
# PP|        enabled: bool,
# WX|        homeserver: str,
# PY|        user_id: str,
# ZN|        access_token: str,
# XY|        password: str,
# HR|        device_id: str,
# PW|        allowed_room_ids: list,
# BW|        sync_timeout: int,
# SB|        bot_prefix: str,
# VZ|        on_reply_sent: OnReplySent = None,
# BR|        show_tool_details: bool = True,
# PX|        media_dir: str = "",
# JZ|        filter_tool_messages: bool = False,
# XW|        filter_thinking: bool = False,
# NS|        dm_policy: str = "open",
# KW|        group_policy: str = "open",
# SW|        allow_from: Optional[list] = None,
# TN|        deny_message: str = "",
# ZW|    ):
# XT|        super().__init__(
# YK|            process,
# MH|            on_reply_sent=on_reply_sent,
# SV|            show_tool_details=show_tool_details,
# MB|            filter_tool_messages=filter_tool_messages,
# XQ|            filter_thinking=filter_thinking,
# HN|            dm_policy=dm_policy,
# WS|            group_policy=group_policy,
# VP|            allow_from=allow_from,
# RS|            deny_message=deny_message,
# ZX|        )
# BM|        self.enabled = enabled
# SX|        self.homeserver = homeserver
# NN|        self.user_id = user_id
# NM|        self.access_token = access_token
# XX|        self.password = password
# VS|        self.device_id = device_id or "CoPawMatrix001"
# BQ|        self.allowed_room_ids = set(allowed_room_ids or [])
# ZJ|        self.sync_timeout = sync_timeout or 30000
# RV|        self.bot_prefix = bot_prefix
# HW|        self._media_dir = (
# PH|            Path(media_dir).expanduser() if media_dir else _DEFAULT_MEDIA_DIR
# VZ|        )
# QW|        self._client: Optional[Any] = None
# RW|        self._sync_task: Optional[asyncio.Task] = None
# ZQ|        self._client_initialized = False
# WR|        self._typing_tasks: dict[str, asyncio.Task] = {}
# WR|
# KS|        if self.enabled and self.homeserver and self.user_id:
# BJ|            try:
# HS|                self._client = self._init_client()
# BR|                logger.info("matrix: channel initialized (enabled=%s, homeserver=%s, user_id=%s)", self.enabled, self.homeserver, self.user_id)
# PS|            except Exception:
# MY|                logger.exception("matrix: failed to init client")
# TM|                self._client = None
# ZR|        else:
# QS|            if not self.enabled:
# TX|                logger.debug("matrix: channel disabled (enabled=false)")
# QH|            elif not self.homeserver:
# PB|                logger.info("matrix: channel disabled (homeserver empty)")
# BK|            elif not self.user_id:
# HY|                logger.info("matrix: channel disabled (user_id empty)")
# BK|
# NM|    def set_enqueue(self, cb) -> None:
# PX|        """Set enqueue callback (called by ChannelManager)."""
# SQ|        super().set_enqueue(cb)
# YT|        logger.info("matrix: set_enqueue called - _enqueue is %s", "SET" if cb else "None")
# ST|        if cb:
# JW|            logger.debug("matrix: enqueue callback=%s", cb)
# HT|
# SX|    def _init_client(self) -> Any:
# JX|        """Initialize Matrix client with auth."""
# KM|        from nio import AsyncClient
# WY|
# RZ|        client = AsyncClient(
# SN|            homeserver=self.homeserver,
# NW|            user=self.user_id,
# ZN|            device_id=self.device_id,
# XZ|        )
# BK|
# VW|        if self.access_token:
# BQ|            client.access_token = self.access_token
# NS|        elif self.password:
# NH|            # Password login will be done in start()
# NV|            pass
# ZR|        else:
# YX|            raise ValueError("matrix: either access_token or password required")
# KZ|
# YH|        self._register_event_handlers(client)
# JT|        return client
# XB|
# QN|    def _register_event_handlers(self, client: Any) -> None:
# XB|        """Register Matrix event handlers."""
# RB|        from nio import MatrixRoom, RoomMessageText, RoomMessageImage
# WP|
# MH|        async def handle_text(room: MatrixRoom, event: RoomMessageText):
# ZN|            await self._handle_message(room, event, ContentType.TEXT, event.body)
# QZ|
# VJ|        async def handle_image(room: MatrixRoom, event: RoomMessageImage):
# PW|            await self._handle_message(room, event, ContentType.IMAGE, event.url)
# QS|
# MK|        client.add_event_callback(handle_text, RoomMessageText)
# BN|        client.add_event_callback(handle_image, RoomMessageImage)
# XS|
# YX|    async def _handle_message(
# QS|        self, room: Any, event: Any, content_type: ContentType, content: str
# BJ|    ) -> None:
# QW|        """Handle incoming Matrix message."""
# NP|        logger.info(f"matrix: received message in room {room.room_id} from {event.sender}")
# JM|
# TM|        # Whitelist filter
# QN|        if self.allowed_room_ids and room.room_id not in self.allowed_room_ids:
# XM|            logger.debug("matrix: room %s not in whitelist", room.room_id)
# BP|            return
# HV|
# JP|        logger.info(f"matrix: allowed_room_ids check passed (value: {self.allowed_room_ids})")
# VX|
# VJ|        logger.info(f"matrix: processing message from {event.sender}")
# NT|
# VN|        # Skip own messages - check localpart to handle domain differences
# QW|        sender_localpart = event.sender.split(':')[0] if ':' in event.sender else event.sender
# RR|        user_localpart = self.user_id.split(':')[0] if ':' in self.user_id else self.user_id
# YZ|        logger.debug("matrix: skip-own-message check: sender_localpart=%s, user_localpart=%s, equal=%s", sender_localpart, user_localpart, sender_localpart == user_localpart)
# SX|        if sender_localpart == user_localpart:
# RV|            logger.debug("matrix: skipping own message from %s", event.sender)
# BP|            return
# VQ|
# QB|        sender_id = event.sender
# PS|        room_id = room.room_id
# BW|        is_group = True  # Matrix rooms are always groups
# QZ|
# KR|        allowed, error_msg = self._check_allowlist(sender_id, is_group)
# RZ|        if not allowed:
# ZK|            logger.info(
# ZW|                "matrix allowlist blocked: sender=%s room=%s",
# NB|                sender_id,
# SM|                room_id,
# RB|            )
# BJ|            try:
# BV|                await self._client.room_send(
# XP|                    room_id=room_id,
# YP|                    message_type="m.room.message",
# KX|                    content={"msgtype": "m.text", "body": error_msg},
# PY|                )
# PS|            except Exception:
# TW|                logger.debug("matrix reject failed room_id=%s", room_id)
# BP|            return
# NB|
# JQ|        # Build content parts
# RB|        content_parts = []
# NP|        if content_type == ContentType.TEXT:
# TN|            content_parts.append(TextContent(type=ContentType.TEXT, text=content or ""))
# WZ|        elif content_type == ContentType.IMAGE:
# ZX|            content_parts.append(
# RP|                ImageContent(type=ContentType.IMAGE, image_url=content)
# YS|            )
# XN|
# YN|        if not content_parts:
# PK|            content_parts.append(TextContent(type=ContentType.TEXT, text=""))
# ZR|
# MZ|        native = {
# ZW|            "channel_id": self.channel,
# YQ|            "sender_id": sender_id,
# QH|            "content_parts": content_parts,
# PR|            "meta": {
# NB|                "room_id": room_id,
# RV|                "event_id": event.event_id,
# ZZ|                "is_group": True,
# QZ|            },
# TM|        }
# NH|
# KV|        logger.info(f"matrix: built native payload for sender {sender_id}")
# ZK|
# XN|        if self._enqueue is not None:
# YT|            logger.info("matrix: enqueuing message to CoPaw")
# MH|            self._enqueue(native)
# RQ|            # Start typing heartbeat (refresh every 25s to keep alive)
# KR|            if room_id not in self._typing_tasks or self._typing_tasks[room_id].done():
# XT|                self._typing_tasks[room_id] = asyncio.create_task(self._typing_heartbeat(room_id))
# WT|            logger.info("matrix: STARTED typing heartbeat for room=%s (enqueue succeeded)", room_id)
# ZR|        else:
# PP|            logger.error("matrix: _enqueue not set, message dropped")
# MP|    async def _login_with_password(self) -> bool:
# PT|        """Login with password and store access token."""
# WS|        logger.info("matrix: _login_with_password called")
# KK|
# VR|        from nio import LoginError
# PZ|
# JW|        if not self.password or not self._client:
# VB|            return False
# VQ|
# BJ|        try:
# NM|            response = await self._client.login(
# MX|                password=self.password,
# VW|                device_name="CoPaw Matrix Bot",
# QX|            )
# ZN|            self.access_token = response.access_token
# TS|            self._client.access_token = response.access_token
# WP|            logger.info("matrix: logged in with password, token obtained")
# ZT|            return True
# KZ|        except LoginError as e:
# VX|            logger.error("matrix: login failed: %s", e)
# VB|            return False
# XP|
# TQ|    async def _sync_forever(self) -> None:
# MB|        """Run sync forever with proper error handling."""
# BT|        if not self._client:
# BP|            return
# VJ|
# PK|        logger.info("matrix: _sync_forever starting - has_access_token=%s, has_password=%s", bool(self.access_token), bool(self.password))
# KJ|
# BJ|        try:
# ZN|            # Login with password if no token
# JK|            if not self.access_token and self.password:
# XM|                if not await self._login_with_password():
# PS|                    logger.error("matrix: cannot start without valid auth")
# BP|                    return
# NZ|
# BZ|            timeout_ms = self.sync_timeout
# JM|            logger.info("matrix: starting sync (timeout=%d ms)", timeout_ms)
# BK|
# WW|            # Set online presence
# BJ|            try:
# RY|                await self._client.set_presence("online", status_msg="CoPaw Bot is ready")
# BJ|                logger.info("matrix: presence set to ONLINE")
# SB|            except Exception as e:
# SM|                logger.warning("matrix: could not set presence: %s", e)
# BP|
# WQ|            await self._client.sync_forever(timeout=timeout_ms)
# SQ|        except asyncio.CancelledError:
# NJ|            logger.debug("matrix: sync cancelled")
# WH|            raise
# PS|        except Exception:
# KM|            logger.exception("matrix: sync error")
# WH|            raise
# NM|
# XW|    @classmethod
# RM|    def from_env(
# QM|        cls,
# SK|        process: ProcessHandler,
# VZ|        on_reply_sent: OnReplySent = None,
# TM|    ) -> "MatrixChannel":
# VK|        import os
# WY|
# VK|        allow_from_env = os.getenv("MATRIX_ALLOW_FROM", "")
# VK|        allow_from = (
# SS|            [s.strip() for s in allow_from_env.split(",") if s.strip()]
# RK|            if allow_from_env
# JW|            else []
# TZ|        )
# HB|
# XJ|        # Parse allowed room IDs
# HV|        allowed_rooms_env = os.getenv("MATRIX_ALLOWED_ROOM_IDS", "")
# YK|        allowed_room_ids = (
# HB|            [s.strip() for s in allowed_rooms_env.split(",") if s.strip()]
# WX|            if allowed_rooms_env
# JW|            else []
# RR|        )
# NP|
# NH|        return cls(
# BR|            process=process,
# BP|            enabled=os.getenv("MATRIX_CHANNEL_ENABLED", "0") == "1",
# TM|            homeserver=os.getenv("MATRIX_HOMESERVER", ""),
# RH|            user_id=os.getenv("MATRIX_USER_ID", ""),
# RW|            access_token=os.getenv("MATRIX_ACCESS_TOKEN", ""),
# XQ|            password=os.getenv("MATRIX_PASSWORD", ""),
# ZX|            device_id=os.getenv("MATRIX_DEVICE_ID", "CoPawMatrix001"),
# XY|            allowed_room_ids=allowed_room_ids,
# WM|            sync_timeout=int(os.getenv("MATRIX_SYNC_TIMEOUT", "30000")),
# TZ|            bot_prefix=os.getenv("MATRIX_BOT_PREFIX", ""),
# MH|            on_reply_sent=on_reply_sent,
# MX|            show_tool_details=os.getenv("MATRIX_SHOW_TOOL_DETAILS", "1") == "1",
# HB|            dm_policy=os.getenv("MATRIX_DM_POLICY", "open"),
# QZ|            group_policy=os.getenv("MATRIX_GROUP_POLICY", "open"),
# VP|            allow_from=allow_from,
# ZQ|            deny_message=os.getenv("MATRIX_DENY_MESSAGE", ""),
# TQ|        )
# RN|
# XW|    @classmethod
# QB|    def from_config(
# QM|        cls,
# SK|        process: ProcessHandler,
# BB|        config: dict,
# VZ|        on_reply_sent: OnReplySent = None,
# BR|        show_tool_details: bool = True,
# JZ|        filter_tool_messages: bool = False,
# XW|        filter_thinking: bool = False,
# TM|    ) -> "MatrixChannel":
# PQ|        c = config if isinstance(config, dict) else {}
# MV|
# YN|        def _get_str(key: str) -> str:
# TZ|            return str(c.get(key) or "").strip()
# RX|
# NB|        def _get_list(key: str) -> list:
# HN|            val = c.get(key)
# MR|            if isinstance(val, list):
# PH|                return val
# SN|            if isinstance(val, str) and val:
# ZJ|                return [s.strip() for s in val.split(",") if s.strip()]
# YJ|            return []
# XW|
# NH|        return cls(
# BR|            process=process,
# QV|            enabled=bool(c.get("enabled", False)),
# MW|            homeserver=_get_str("homeserver"),
# ZR|            user_id=_get_str("user_id"),
# TN|            access_token=_get_str("access_token"),
# SH|            password=_get_str("password"),
# RM|            device_id=_get_str("device_id") or "CoPawMatrix001",
# TM|            allowed_room_ids=_get_list("allowed_room_ids"),
# YZ|            sync_timeout=c.get("sync_timeout", 30000),
# PQ|            bot_prefix=_get_str("bot_prefix"),
# MH|            on_reply_sent=on_reply_sent,
# SV|            show_tool_details=show_tool_details,
# BY|            # Override manager-provided flags with actual config values (manager uses getattr on dict, which fails)
# TZ|            filter_tool_messages=c.get("filter_tool_messages", filter_tool_messages),
# PZ|            filter_thinking=c.get("filter_thinking", filter_thinking),
# YS|            dm_policy=c.get("dm_policy") or "open",
# JQ|            group_policy=c.get("group_policy") or "open",
# WK|            allow_from=_get_list("allow_from"),
# TK|            deny_message=_get_str("deny_message"),
# RW|        )
# QR|
# BB|    async def start(self) -> None:
# BH|        if not self.enabled or not self._client:
# TS|            logger.debug(
# YZ|                "matrix: start() skipped (enabled=%s, client=%s)",
# BV|                self.enabled,
# TM|                "initialized" if self._client else "not initialized",
# VT|            )
# BP|            return
# NN|        logger.info("matrix: start() - _enqueue status: %s", "SET" if self._enqueue else "None")
# YB|
# WK|        self._sync_task = asyncio.create_task(
# KB|            self._sync_forever(),
# VR|            name="matrix_sync",
# TK|        )
# WT|        logger.info("matrix: channel started (sync task created)")
# SS|
# JK|    async def stop(self) -> None:
# QS|        if not self.enabled:
# BP|            return
# NT|        if self._sync_task:
# VH|            self._sync_task.cancel()
# BJ|            try:
# MN|                await asyncio.wait_for(self._sync_task, timeout=10)
# NB|            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
# NV|                pass
# PP|            self._sync_task = None
# VT|        if self._client:
# BJ|            try:
# VW|                await self._client.close()
# PT|            except Exception as exc:
# PB|                logger.debug("matrix stop: %s", exc)
# TM|            self._client = None
# VQ|        logger.info("matrix: channel stopped")
# WV|
# KB|    async def send(
# HK|        self,
# ZX|        to_handle: str,
# BP|        text: str,
# NV|        meta: Optional[dict] = None,
# BJ|    ) -> None:
# RQ|        """Send text to room_id."""
# YV|        logger.info("matrix: send() called to_handle=%s, text_len=%d, meta_keys=%s", to_handle, len(text), list(meta.keys()) if meta else [])
# VJ|
# BH|        if not self.enabled or not self._client:
# YT|            logger.warning("matrix: send() skipped - enabled=%s, client=%s", self.enabled, "initialized" if self._client else "None")
# BP|            return
# XT|
# QR|        meta = meta or {}
# HK|        room_id = meta.get("room_id") or to_handle
# BM|        if not room_id:
# KN|            logger.warning("matrix send: no room_id in to_handle or meta")
# BP|            return
# XY|
# YS|        prefix = meta.get("bot_prefix", "") or self.bot_prefix
# JK|        if prefix and text:
# PP|            text = prefix + text
# QY|
# BJ|        try:
# BV|            await self._client.room_send(
# XP|                room_id=room_id,
# YP|                message_type="m.room.message",
# ZW|                content={"msgtype": "m.text", "body": text},
# XY|            )
# KB|            logger.debug("matrix: sent message to %s", room_id)
# PS|        except Exception:
# YT|            logger.exception("matrix send failed")
# TK|    async def send_media(
# HK|        self,
# ZX|        to_handle: str,
# NP|        part: OutgoingContentPart,
# NV|        meta: Optional[dict] = None,
# BJ|    ) -> None:
# TN|        """Send media to room_id."""
# BH|        if not self.enabled or not self._client:
# BP|            return
# MS|
# QR|        meta = meta or {}
# HK|        room_id = meta.get("room_id") or to_handle
# BM|        if not room_id:
# YH|            logger.warning("matrix send_media: no room_id in to_handle or meta")
# BP|            return
# WP|
# HX|        part_type = getattr(part, "type", None)
# BJ|        try:
# JJ|            if part_type == ContentType.IMAGE:
# WY|                image_url = getattr(part, "image_url", None)
# QM|                if image_url:
# BV|                    await self._client.room_send(
# XP|                        room_id=room_id,
# YP|                        message_type="m.room.message",
# BK|                        content={
# QQ|                            "msgtype": "m.image",
# WP|                            "url": image_url,
# PP|                            "body": "Image",
# WX|                        },
# VV|                    )
# ZV|            elif part_type == ContentType.TEXT:
# XP|                text = getattr(part, "text", None)
# NB|                if text:
# NX|                    await self.send(to_handle, text, meta)
# PS|        except Exception:
# XQ|            logger.exception("matrix send_media failed")
# XJ|    async def on_event_message_completed(
# HK|        self,
# XQ|        request: Any,
# ZX|        to_handle: str,
# YN|        event: Any,
# XM|        send_meta: dict,
# BJ|    ) -> None:
# ZK|        logger.info(
# XX|            "matrix: on_event_message_completed - to_handle=%s, room_id=%s, event_id=%s",
# TS|            to_handle,
# WN|            send_meta.get("room_id"),
# MM|            getattr(event, "event_id", None),
# JV|        )
# BJ|        await super().on_event_message_completed(request, to_handle, event, send_meta)
# NJ|        # Stop typing heartbeat for this room
# QZ|        room_id = send_meta.get("room_id") or to_handle
# JM|        task = self._typing_tasks.pop(room_id, None)
# JX|        if task and not task.done():
# PR|            task.cancel()
# BJ|            try:
# BX|                await asyncio.wait_for(task, timeout=2)
# XR|            except (asyncio.CancelledError, asyncio.TimeoutError):
# NV|                pass
# SK|
# JM|    def resolve_session_id(
# QW|
# HK|        self,
# TS|        sender_id: str,
# YP|        channel_meta: Optional[dict] = None,
# KQ|    ) -> str:
# JR|        """Session by room_id (one session per room)."""
# SY|        meta = channel_meta or {}
# SX|        room_id = meta.get("room_id")
# VX|        if room_id:
# YR|            return f"matrix:{room_id}"
# PX|        return f"matrix:{sender_id}"
# NT|
# ZK|    def get_to_handle_from_request(self, request: Any) -> str:
# ZX|        """Send target is room_id from meta or session_id suffix."""
# PW|        meta = getattr(request, "channel_meta", None) or {}
# SX|        room_id = meta.get("room_id")
# VX|        if room_id:
# ZM|            return str(room_id)
# PM|        sid = getattr(request, "session_id", "")
# RB|        if sid.startswith("matrix:"):
# WS|            return sid.split(":", 1)[-1]
# VT|        return getattr(request, "user_id", "") or ""
# RJ|
# WH|    def build_agent_request_from_native(self, native_payload: Any) -> Any:
# HM|        """Build AgentRequest from Matrix native dict."""
# JN|        payload = native_payload if isinstance(native_payload, dict) else {}
# TR|        channel_id = payload.get("channel_id") or self.channel
# XB|        sender_id = payload.get("sender_id") or ""
# ZY|        content_parts = payload.get("content_parts") or []
# WX|        meta = payload.get("meta") or {}
# QW|        session_id = self.resolve_session_id(sender_id, meta)
# YQ|        user_id = str(meta.get("sender_id") or sender_id)
# ZK|
# HH|        request = self.build_agent_request_from_user_content(
# JQ|            channel_id=channel_id,
# KN|            sender_id=sender_id,
# PY|            session_id=session_id,
# RK|            content_parts=content_parts,
# QB|            channel_meta=meta,
# VB|        )
# VW|        request.user_id = user_id
# MK|        request.channel_meta = meta
# ZX|        return request
# PW|
# JX|    def to_handle_from_target(self, *, user_id: str, session_id: str) -> str:
# PM|        """Cron dispatch: use session_id suffix as room_id."""
# YM|        if session_id.startswith("matrix:"):
# XW|            return session_id.split(":", 1)[-1]
# HJ|        return user_id
# NP|
# ZK|    def get_to_handle_from_request(self, request: Any) -> str:
# QH|        """Send target is room_id from channel_meta or session_id.
# KM|        Override BaseChannel which returns user_id.
# QP|        """
# PW|        meta = getattr(request, "channel_meta", None) or {}
# SX|        room_id = meta.get("room_id")
# VX|        if room_id:
# ZM|            return str(room_id)
# PM|        sid = getattr(request, "session_id", "")
# RB|        if sid.startswith("matrix:"):
# WS|            return sid.split(":", 1)[-1]
# QM|        return ""
# PZ|
# YJ|    async def _typing_heartbeat(self, room_id: str) -> None:
# HT|        """Periodically refresh typing to keep it alive during processing."""
# BJ|        try:
# RT|            # Send initial typing immediately
# NW|            await self._set_typing(room_id, True)
# SH|            logger.debug("matrix: typing heartbeat initial start for room=%s", room_id)
# MS|            while True:
# JQ|                await asyncio.sleep(25)  # Refresh every 25s (less than 30s timeout)
# NW|                await self._set_typing(room_id, True)
# WT|                logger.debug("matrix: typing heartbeat refreshed for room=%s", room_id)
# SQ|        except asyncio.CancelledError:
# YJ|            # Send final stop when cancelled
# KV|            await self._set_typing(room_id, False)
# TK|            logger.info("matrix: typing heartbeat cancelled for room=%s", room_id)
# WH|            raise
# SB|        except Exception as e:
# QS|            logger.warning("matrix: typing heartbeat error for room=%s: %s", room_id, e)
# HR|
# SN|
# HT|    async def _set_typing(self, to_handle: str, is_typing: bool) -> None:
# KH|        """Send typing indicator to the room.
# KT|        Args:
# JZ|            to_handle: room_id (from get_to_handle_from_request)
# TQ|            is_typing: True to start typing, False to stop
# JT|        """
# BH|        if not self.enabled or not self._client:
# BP|            return
# XR|        room_id = to_handle
# BM|        if not room_id:
# BP|            return
# BJ|        try:
# YR|            # Default timeout 30s; when stopping, timeout doesn't matter
# QM|            timeout = 30_000 if is_typing else 0
# KW|            await self._client.room_typing(
# XP|                room_id=room_id,
# YV|                typing_state=is_typing,
# MK|                timeout=timeout,
# HX|            )
# ZK|            logger.info(
# YB|                "matrix: typing %s sent to room=%s",
# PM|                "START" if is_typing else "STOP",
# SM|                room_id,
# KB|            )
# PS|        except Exception:
# KS|            # Non-critical; continue processing
# XH|            logger.debug("matrix: typing notification failed for room=%s", room_id)
