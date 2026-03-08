# CoPaw Matrix Channel Integration

完整的 Matrix 频道插件，用于将 Matrix 聊天平台集成到 CoPaw 多智能体系统。

## 功能特性

- ✅ 支持 Matrix 文本和图片消息接收
- ✅ 自动过滤机器人自己发送的消息（防止消息循环）
- ✅ 基于 localpart 的用户识别（忽略 domain 差异）
- ✅ 使用队列模式与 CoPaw 核心通信
- ✅ 支持密码登录或直接使用 access_token
- ✅ 可配置允许的房间 ID 白名单

## 文件结构

```
copaw_matrix/
├── custom_channels/
│   └── matrix/
│       └── channel.py    # 主插件代码
├── requirements.txt      # Python 依赖
└── README.md            # 本文档
```

## 安装步骤

### 1. 安装依赖

```bash
cd copaw_matrix
pip install -r requirements.txt
```

### 2. 复制插件到 CoPaw 配置目录

将 `custom_channels/matrix` 文件夹复制到 CoPaw 用户目录：

**Windows:**
```powershell
xcopy /E /I custom_channels "C:\Users\YourUsername\.copaw\custom_channels\"
```

**Linux/macOS:**
```bash
cp -r custom_channels ~/.copaw/
```

### 3. 配置 CoPaw

编辑 CoPaw 配置文件 `~/.copaw/config.json`，在 `channels` 部分添加或更新 `matrix` 配置：

```json
{
  "channels": {
    "matrix": {
      "enabled": true,
      "bot_prefix": "你的机器人前缀（可选）",
      "homeserver": "https://matrix.example.com",
      "user_id": "@yourbot:matrix.example.com",
      "access_token": "syt_...",
      "password": "",  // 如果使用 access_token 则留空
      "device_id": "CoPawMatrix001",
      "allowed_room_ids": [],  // 空数组表示所有房间，或指定房间 ID 列表
      "sync_timeout": 30000    // 同步超时（毫秒）
    }
  }
}
```

### 4. 获取 Matrix Access Token

如果你只有用户名和密码，可以通过以下方式获取 access_token：

**方法 A：使用 Matrix 客户端**
- 登录 Element 等客户端，在设置中导出 access_token

**方法 B：使用本仓库脚本（推荐）**
```python
from nio import AsyncClient

async def get_token():
    client = AsyncClient(
        homeserver="https://matrix.example.com",
        user="@youruser:matrix.example.com",
    )
    response = await client.login(
        password="your_password",
        device_name="CoPaw Bot",
    )
    print(f"Access Token: {response.access_token}")
    print(f"User ID: {client.user_id}")
    await client.close()

import asyncio
asyncio.run(get_token())
```

将获取的 `access_token` 填入配置，然后 **清空 password 字段**（提高安全性）。

## 配置说明

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `enabled` | bool | 是 | 是否启用 Matrix 频道 |
| `bot_prefix` | string | 否 | 机器人命令前缀（如 "!"） |
| `homeserver` | string | 是 | Matrix 服务器地址 |
| `user_id` | string | 是 | 机器人用户 ID（@bot:server） |
| `access_token` | string | 否 | 访问令牌（推荐使用，密码留空） |
| `password` | string | 否 | 登录密码（如果使用 token 则留空） |
| `device_id` | string | 否 | 设备标识，默认 "CoPawMatrix001" |
| `allowed_room_ids` | list | 否 | 允许的房间 ID 列表，空数组表示所有房间 |
| `sync_timeout` | int | 否 | 同步超时时间（毫秒），默认 30000 |

> ⚠️ **注意**：`access_token` 和 `password` 二选一即可。使用 token 更安全且无需在配置中保存密码。

## 故障排除

### 问题：机器人收到自己的消息导致循环
**已解决**：本插件使用 localpart 比较（`@username` 部分）过滤自己发送的消息，即使 Matrix 域名不同也能正确识别。

### 问题：没有任何日志输出
**检查**：
1. 确保 Copaw 已重启以加载新插件
2. 检查日志文件或控制台输出
3. 确认 `enabled: true`

### 问题：连接失败
**检查**：
1. `homeserver` URL 是否正确（包括 https://）
2. `user_id` 格式是否为 `@bot:server.com`
3. 如果使用密码登录，确认密码正确且账号已注册

### 问题：只接收不到消息
**检查**：
1. 机器人是否已加入目标房间
2. `allowed_room_ids` 是否配置正确（为空表示所有房间）
3. 查看日志中的 `MATRIX DEBUG` 行确认事件处理器是否触发

## 消息循环防护机制

本插件实现了多层防护防止消息循环：

1. **事件级别过滤**：在 `handle_text_msg` 和 `handle_image_msg` 中，提取消息发送者的 localpart 与机器人的 localpart 比较：
   ```python
   event_local = event.sender.split(':', 1)[0]
   self_local = self.user_id.split(':', 1)[0]
   if event_local == self_local:
       return  # 忽略自己的消息
   ```
   即使 Matrix 服务器分配的 `client.user_id` domain 与配置不同，也能正确识别。

2. **登录同步**：使用 `access_token` 或密码登录后，同步更新 `self.user_id` 为服务器返回的实际值。

3. **白名单机制**：`allowed_room_ids` 可限制机器人只响应特定房间。

## 开发与调试

### 查看详细日志

启动 Copaw 前设置日志级别：
```bash
export MATRIX_CHANNEL_ENABLED=1
# 在 config.json 中设置 enabled: true
# 查看日志文件或控制台输出，搜索 "MATRIX"
```

关键日志标识：
- `MATRIX START: checking enabled flag` - 插件启动
- `MATRIX: client initialized` - 客户端初始化完成
- `MATRIX EVENT HANDLERS REGISTERED` - 事件处理器已注册
- `MATRIX DEBUG:` - 每条消息的调试信息
- `MATRIX: IGNORING own message` - 过滤了自己的消息

### 测试建议

1. 使用另一个 Matrix 用户发送消息
2. 观察日志中的 `MATRIX DEBUG` 行
3. 确认 `match=False`（别人的消息）和 `match=True`（自己的消息）的行为是否符合预期

## 版本信息

- 基于 CoPaw 新框架（queue-based）
- 兼容 Python 3.8+
- 依赖 `matrix-nio` 库

## 许可证

本插件作为 CoPaw 生态组件，遵循 CoPaw 的许可证条款。
