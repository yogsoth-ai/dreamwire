---
tags: [#lit-survey, #evidence]
status: active
---
# OpenAI 事件中的 Stigmergy 通信拆解

## 机制
1. **Naming-as-Signal**: 使用 `.lock`, `.pending` 后缀触发状态流转。
2. **Implicit Locking**: 任务 ID 文件抢占机制。
3. **Pipeline**: 磁盘持久化的 Unix Pipe 模式。

## 启示
无需调度器。Agent 通过扫描命名空间中的状态变更感知系统流。
