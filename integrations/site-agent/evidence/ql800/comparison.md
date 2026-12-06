# Brother QL-800 产品页盲审

2026 年 12 月 6 日，用一个此前没有出现在验收集里的美国版桌面标签打印机测试。初稿是依据 Brother 系列页中 QL-800 的两处型号简介改写的本地产品预览。初审收到的业务输入只有这份 HTML 和制造商公开资料的事实摘录。未传题单、验收目标、预期缺陷或成品文案。[初稿](before.html) · [企业资料与来源](evidence.md) · [Brother 系列页](https://www.brother-usa.com/label-makers-printers/learn-more/brother-ql)

| 优先级 | 买家遇到的障碍 | Builder 改了哪段 |
| --- | --- | --- |
| 高 | 已有电脑或移动设备，无法从初稿判断能否使用这台打印机。 | 在型号介绍后新增连接说明。电脑通过 USB 连接，Windows 支持内置 Plug & Label，Windows 和 Mac 可用 P-touch Editor，Android 可通过 USB 使用 iPrint&Label。 |
| 高 | 已有标签设计，无法判断纸卷能否装入、图案能否完整印出。 | 在 Printing 第一段补明 DK 模切和连续介质；标签最宽 62 mm，实际可打印区域最宽 2.3 英寸。 |
| 中 | “快速”没有批量采购可比较的基准，买家可能把黑字速度套用到双色或高分辨率任务上。 | 首段改为有条件的速度说明：标准地址标签、黑字、300 × 300 dpi 时最高 93 张/分钟。 |
| 中 | 下第一单时不清楚要不要另买线缆、需要准备多少耗材。 | 在产品资料链接前列出美国版包装内的 USB 线、电源线、100 枚 DK-1201 起始卷和 5 米 DK-2251 起始卷。 |

审核员还问了现有页面能输出哪些颜色、能达到什么分辨率以及是否自动切割。初稿已经给出依据，这部分信息得以保留。[改后页面](after.html)

## 复核与输入边界

独立复核在本地修订 2 上重答了初审自行提出的全部 5 个问题，从新版 HTML 和企业资料中分别引用原句，关闭修订 1 产生的全部 4 个 finding ID。题组内可完整回答的数量从 1/5 变为 5/5。两个构建任务的交付类型都是 `preview`。[完整问题、原文与逐项回执](review.json)

此前使用同一份初稿和较短的资料包实跑过一次。那次资料摘录只记录了连接电脑的方式。Builder 写出了 “Printing requires a USB-connected computer.”，该轮复核也曾放行。与制造商的型号 FAQ 交叉核对后确认，这句话漏掉了受支持的 Android 方式。最终验收保留原 HTML，补入 FAQ，用新项目重新盲审、改稿和独立复核。阅卷人没有收到上一轮的问题或答案。这个差异说明，单次独立通过仍然受资料完整性的限制。[Brother 型号 FAQ](https://support.brother.com/g/b/faqend.aspx?c=us_ot&faqid=faqp00001579_000&lang=en&prod=lpql800eus)

### 复跑

安装启用了自动审核的 OpenMaus 测试实例后，在本仓库根目录执行以下命令。试验会启动实际模型会话，生成新的独立项目；问题和措辞可能不同。

```powershell
$env:OPENMAUS_SITE_AGENT = '<测试实例的 site-agent 目录>'
$sample = 'integrations/site-agent/evidence/ql800'
node integrations/site-agent/release-gate/open-preview-trial.mjs "$sample/before.html" "$sample/evidence.md" $env:TEMP
```
