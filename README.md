# CoPaw Matrix 频道插件 - 安装指南

本文档提供完整的 CoPaw Matrix 频道插件安装和配置流程。

## 功能特性

- 通过 Matrix 协议收发消息
- **持续输入指示器**：机器人处理消息时会持续显示"正在输入"状态（每25秒刷新），避免超时消失
- 支持多房间会话管理
- 支持图片和文本消息
- 完整的权限控制（白名单、DM/群组策略）

## 前置要求

1. **已安装 CoPaw**：确保 CoPaw 正常运行
2. **Matrix 账号**：拥有 bot 账号的 access token 或密码
3. **Python 环境**：已安装 `matrix-nio` 库
   ```bash
   pip install matrix-nio
   ```

## 安装步骤

### 1. 准备插件文件

将以下文件保存到 CoPaw 的自定义频道目录：

```
~/.copaw/custom_channels/matrix/
├── channel.py      # 主插件代码
├── __init__.py     # 插件初始化
└── README.md       # 本文档
```

如果目标目录不存在，请创建：
```bash
mkdir -p ~/.copaw/custom_channels/matrix
```

### 2. 配置文件

编辑 CoPaw 主配置文件 `~/.copaw/config.json`，在 `channels` 部分添加或更新 `matrix` 配置：

```json
{
  "channels": {
    "matrix": {
      "enabled": true,
      "bot_prefix": "",
      "filter_tool_messages": true,
      "filter_thinking": true,
      "dm_policy": "open",
      "group_policy": "open",
      "allow_from": [],
      "deny_message": "",
      "homeserver": "https://matrix.your-homeserver.com",
      "user_id": "@your_bot:your-homeserver.com",
      "access_token": "syt_YOUR_ACCESS_TOKEN_HERE",
      "password": "",
      "device_id": "CoPawMatrixBot",
      "allowed_room_ids": null,
      "sync_timeout": 30000
    }
  }
}
```

**字段说明**：

| 字段 | 说明 | 必填 |
|------|------|------|
| `enabled` | 是否启用频道 | 是 |
| `homeserver` | Matrix homeserver URL | 是 |
| `user_id` | Bot 用户 ID（完整格式） | 是 |
| `access_token` | 访问令牌（推荐） | 二选一 |
| `password` | 账号密码（备选） | 二选一 |
| `allowed_room_ids` | 允许的房间 ID 列表，空表示所有房间 | 否 |
| `sync_timeout` | 同步超时（毫秒），默认 30000 | 否 |

### 3. 获取 Matrix Access Token

**推荐方式**：使用现有 Matrix 客户端（如 Element）获取 access token：

1. 登录你的 bot 账号
2. 访问 `https://matrix.your-homeserver.com/_matrix/client/r0/account/whoami`
   - 或使用 Element：设置 → 帮助 & 关于 → access token
3. 复制 `access_token` 填入配置

**密码方式**：如果使用密码登录，请将 `access_token` 留空，填写 `password` 字段。插件启动时会自动登录并保存 token。

### 4. 设置房间白名单（可选）

如果只允许特定房间使用机器人，在 `config.json` 中设置：

```json
"allowed_room_ids": ["!roomid1:matrix.your-homeserver.com", "!roomid2:matrix.your-homeserver.com"]
```

留空或 `null` 表示允许所有房间（仍受 `allow_from` 和 `dm_policy` 限制）。

### 5. 重启 CoPaw

重启服务以加载插件：

```bash
# 停止 CoPaw
# 然后重新启动
copaw start
```

### 6. 验证安装

检查日志：
```bash
tail -f ~/.copaw/logs/copaw.log
```

启动成功应看到：
```
INFO: matrix: channel started (sync task created)
INFO: matrix: presence set to ONLINE
```

## 使用说明

### 基本流程

1. **邀请机器人**：在 Matrix 房间中将 bot 用户邀请为成员
2. **发送消息**：机器人会回复会话内容
3. **查看输入状态**：机器人处理消息时会持续显示"正在输入"（约每25秒刷新一次）

### 会话管理

- 每个 Matrix 房间有独立的会话（session_id = `matrix:{room_id}`）
- 使用 `/new` 命令可在当前房间开启新会话
- 旧对话会自动归档到 `memory/YYYY-MM-DD.md` 防止上下文溢出

### 权限控制

在 `config.json` 中可配置：

- `dm_policy`：`open`（允许私信）或 `closed`（拒绝）
- `group_policy`：`open`（允许群组）或 `closed`（拒绝）
- `allow_from`：允许发送消息的用户 ID 列表（白名单）
- `deny_message`：拒绝消息时的回复内容

## 故障排除

### 机器人无反应

1. 检查 `enabled: true` 和配置文件路径
2. 验证 `homeserver` 和 `user_id` 格式正确
3. 确认 access token 有效（重新获取）
4. 检查日志中的错误信息
5. 确保房间在 `allowed_room_ids` 中（如果设置了）

### 输入指示器不显示

1. 确认已应用最新 `channel.py`（包含 typing heartbeat）
2. 检查客户端设置：Element → Settings → Notifications → "Show typing notifications"
3. 处理时间超过30秒会看到刷新（正常）
4. 查看日志是否有 `matrix: typing heartbeat` 相关输出

### 登录失败

- 使用 access token（推荐）而非密码
- 确保 token 未过期
- 检查 homeserver URL 是否可访问

### 收不到消息

- 确认机器人已在房间中（被邀请并加入）
- 检查 `allowed_room_ids` 配置
- 验证 `sync_timeout` 设置合理（默认 30000ms）

## 技术细节

### 输入指示器实现

插件使用心跳机制持续刷新输入状态：

```python
async def _typing_heartbeat(self, room_id: str) -> None:
    try:
        await self._set_typing(room_id, True)  # 第一次立即发送
        while True:
            await asyncio.sleep(25)  # 25秒刷新一次（小于服务器30秒超时）
            await self._set_typing(room_id, True)
    except asyncio.CancelledError:
        await self._set_typing(room_id, False)  # 结束时发送 STOP
        raise
```

每次会话开始时启动心跳任务，消息处理完成后取消任务。

### 文件结构

```
~/.copaw/
├── config.json                 # 主配置
├── custom_channels/
│   └── matrix/
│       ├── channel.py         # 主插件（含 typing heartbeat）
│       └── __init__.py        # 插件导出
└── memory/                     # 会话记忆归档
    └── 2026-03-09.md
```

## 版本信息

- **版本**：1.1.0 (typing heartbeat 增强版)
- **更新日期**：2026-03-09
- **兼容 CoPaw**：2025.12+

## 支持

如有问题，请查看 CoPaw 日志文件获取详细错误信息。
