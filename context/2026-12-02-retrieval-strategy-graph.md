---
tags: [#deep-insight, #design]
status: active
---
# 检索策略：去中心化的概率寻路

## 策略
1. **Locality First**: Agent 下一轮入口由当前碎片生成的 `next-step-pointer` 决定。
2. **Tag 过滤**: 利用 Frontmatter `status` 缩小空间。
3. **随机游走采样**: 采样 3 个碎片进行跳转检索。

## 结论
这不是传统的索引检索，这是在大规模碎片网络下的**基于连接的认知寻路**。
