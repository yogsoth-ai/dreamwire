---
tags: [#design]
status: active
---
# dreamwire v1.0.0 spec

## 1. 核心定义
Dreamwire 是一个自治的、演化的多 agent 协作记忆体。

## 2. 三原语协议
- **Dream (碎片)**: 共享记忆与交流现场。必须包含 frontmatter。
- **Checkpoint**: 扫描所有 `#status/active` 碎片的集合，即系统的当前状态。
- **Stigmergy**: 通过文件碎片的状态变动 (tags/links) 进行异步通信。

## 3. 标签与优先级规范 (强制)
所有碎片必须在 frontmatter 声明：
- **Tags**: 仅限 `#conclusion`, `#lit-survey`, `#evidence`, `#deep-insight`, `#docs`, `#context`, `#conversation`, `#design`。
- **Priority**: `0` (最高) 至 `7` (最低)。Agent 醒来应优先读取高优先级碎片。

## 4. 演化法则
- **Append-only**: 不覆写旧碎片，通过 `supersedes` 链接创建新版。
- **Self-Active**: 通过 `grep "status: active"` 感知任务焦点。
