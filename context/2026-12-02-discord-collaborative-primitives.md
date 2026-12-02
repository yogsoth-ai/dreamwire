---
tags: [#design, #conversation]
status: active
---
# Discord 协作机制的文本映射

## 映射表
- **Channel** -> `#topic/xxx`
- **Thread** -> `reply_to: [filename]`
- **Read-State** -> 按时间戳排序碎片
- **Pin** -> `#status/crystallized`
- **Mention** -> `mentions: [agent-id]`

## 核心洞察
不是依赖 Hub 页，而是依赖一套敏捷的遍历与过滤协议。Agent 醒来应首先过滤 `mentions: [me]` 和 `#status/active`。
