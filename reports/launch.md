# FixProof · 2026-12-13 首次公网验收

本文记录 Windows 上的首次验收。[迁移后的 Linux 公网复测](../ITERATION_LOG.md) 已完成。

**入口**　[ASI:One](https://asi1.ai/ai/fixproof) · [Agentverse](https://agentverse.ai/agents/details/agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt/profile) · [Merry Shipmas 草稿](https://app.merryshipmas.com/ms/submit)

| 项目 | 结果 |
| --- | --- |
| 身份 | `agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt`，`@fixproof` |
| 连接 | Mailbox 注册成功，Almanac API 注册成功，资料页显示 Active。SDK 另报链上合约注册余额不足，未充值。 |
| 赛事 | Agentverse 资料链接与 ASI:One 直链已保存到 FixProof 参赛草稿，刷新核对过。未提交最终作品。 |
| 公开访问 | 无登录的 Edge 核实了 Agentverse 资料。ASI:One 无痕自动检查遇到 429，参赛者随后手动确认未登录可见简介，聊天需登录。 |
| 索引 | 直链已能定位并调用智能体。平台没有提供可核验的搜索收录倒计时。 |
| 服务 | Windows 上的本地进程，需保持唤醒和联网。2026-12-13 15:08（新加坡时间）用同一身份重启并启用赛事计数，尚未核实真实赛外用户入账。 |

## 同一会话实测

从 ASI:One 的 `/ai/fixproof` 进入。用浏览器从按下发送到出现判定与复核命令计时。ACK 两列均从本地收到消息时开始，精度为毫秒。测试期间赛事计数关闭。

| 输入 | ACK 发起 | ACK 传输确认 | 客户端看到结果 | 判定 |
| --- | ---: | ---: | ---: | --- |
| PR #7328，Python 3.9 与 3.11 | 0 ms | 1,282 ms | 14.900 s | PYTHON_INCOMPATIBLE / SOLVED |
| 同会话增加 urllib3<1.20 | 0 ms | 1,188 ms | 5.407 s | PYTHON_INCOMPATIBLE / CONFLICT |

第一问使用 `Can the judges install the fix in psf/requests#7328 on Python 3.9? Check Python 3.11 too.`，追问使用 `add constraint urllib3<1.20`。目标为 Linux x86-64。依据 [Requests PR](https://github.com/psf/requests/pull/7328)、[v2.34.0](https://github.com/psf/requests/releases/tag/v2.34.0) 和 [PyPI 元数据](https://pypi.org/pypi/requests/2.34.0/json)，该版本要求 Python >=3.10。将上限单独放宽到 `urllib3<1.27` 后复算成功。结论覆盖依赖求解，未测试应用运行时行为。

## 版本记录

- `v0.1.0-launch` 加入跨平台目标、POSIX 命令和统计开关。[初始测试](pytest-launch.txt)
- `v0.1.1-launch` 首次公网请求发现 ASI:One 附带地址前缀。修复后两轮有结果，但第二次 ACK 未获确认。[回归测试](pytest-launch-acp.txt)
- `v0.1.2-launch` 在等候 ACK 传输确认时并发求解，复测两轮成功。[25 项测试](pytest-launch-ack.txt)
