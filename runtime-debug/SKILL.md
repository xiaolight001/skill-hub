---
name: runtime-debug
description: [运行时排查] 用运行时日志验证假设后再改代码。在用户要求 Debug、运行时证据、先不要改，或故障必须靠日志才能定位时使用。
---

# 运行时调试

未取证前不改行为。ingest 地址、日志路径、会话 ID 只使用**当前环境给出的值**，禁止写进本文件或业务长期配置。

## 通道（三态，按顺序）

1. **环境通道**：系统或开发者消息里带了 ingest URL 与日志路径 → 按其约定发送 / 写入。JS/TS 走 HTTP ingest（有会话 ID 则带请求头与 `sessionId` 字段）；其它语言向该日志路径追加 NDJSON。
2. **文件通道**：无 ingest、但能写工作区 → 追加到 `debug-runtime.ndjson`。
3. **不可用**：声明无法取证并停止，不要假装已验证。

禁止记录密钥、令牌、密码、个人身份信息。

## 打点

- 先写 3～5 条可证伪假设；每条至少一处打点，payload 带 `hypothesisId`。
- 条数：2～6 条为主，最多 10。优先：函数入参、返回值、关键操作前后、分支、异常值。
- 用语言惯用折叠区包住，便于事后整段删除，例如 `// #region agent log` … `// #endregion`。
- 字段（NDJSON 一行一条）：`location` `message` `data` `timestamp` `hypothesisId`；环境有则加 `sessionId` `runId`。
- 复现前清掉**本会话**旧日志（环境指定了日志文件则只删该文件；文件通道则清空 `debug-runtime.ndjson`）。不要删其它会话的日志。

JS/TS 模板（`INGEST_URL` / `SESSION_ID` 来自当前环境；无会话 ID 则去掉头与字段）：

```js
// #region agent log
fetch(INGEST_URL, { method: "POST", headers: { "Content-Type": "application/json", "X-Debug-Session-Id": SESSION_ID }, body: JSON.stringify({ sessionId: SESSION_ID, location: "file.js:LINE", message: "desc", data: { k: v }, timestamp: Date.now(), hypothesisId: "A", runId: "pre-fix" }) }).then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); }).catch(error => console.error("agent log ingest failed", error));
// #endregion
```

其它语言向日志路径追加一行 JSON，字段相同。

## 复现与判定

请用户按编号步骤复现（环境若提供复现卡片 / 专用标记，用环境约定，不要自造协议）。需要重启的服务在步骤里写明。

读到日志后，对每条假设判定：**成立 / 排除 / 证据不足**，并引用对应日志。日志空或缺失 = 复现失败，重新请用户跑，不要猜。

禁止：无日志就改行为；用 sleep / 人为延时当修复。

## 修复中

- 只根据**成立**的假设改代码。打点全部留着。
- 被排除的假设若已经动过代码，先撤回那些改动，再继续。
- 请用户再跑一遍；验证日志用 `runId: "post-fix"`。对比修复前后同一 `hypothesisId` 的取值/分支。
- 验证未过：不要拆桩。从新子系统再写假设、补打点，进入下一轮。

## 修复后（用户确认无问题之后才做）

1. 删除全部调试折叠区与本次加入的临时日志代码，不要留注释掉的 `fetch` / `print`。
2. 删掉工作区里本次产生的日志文件（如 `debug-runtime.ndjson`、环境指定的 `debug-*.log`）。这些文件不要提交。
3. 向用户说明：根因是什么、改了什么（一两句）。不要写假设对比过程。
4. 未确认成功前，禁止拆桩、禁止宣称已修好。
