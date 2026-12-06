# OpenMaus 建站与发布前审核

OpenMaus 团队完成候选网站后，由 site-agent 为本版创建“发布前 GEO/SEO 独立复核”任务。验收员在建站项目里读成品、对照已授权的企业知识，提交放行或退回意见。负责人在同一个项目里看结果、改稿和发起发布。

## 接入建站团队

在保存 OpenMaus 建站工具的环境运行以下命令。安装程序检查现有文件是否兼容，可重复运行。已启动的 site-agent 服务在下次启动时加载更新。

```powershell
python integrations/site-agent/release-gate/install.py <site-agent目录>
```

1. 使用现有建站流程完成预览。`getSitesBuild` 返回 `preview_ready` 或 `buildPreview` 完成时，读取回执的 `prepublishAudit`。它列出项目、修订、将要交付的文件摘要、页面清单和自动 SEO 发现。独立审核针对实际交付文件，预览服务添加的客服组件可能与交付配置不同。
2. 验收员调用 `getReviewCoverage`，用同一个 `projectId`、`candidatePage` 和 `sourceHash` 读取页面 HTML；遇到 `nextOffset` 时继续分页。在 Builder 的预览中实走询价等关键操作，以当前授权的企业事实核对范围和单位。按页面的发布意图检查标题、摘要、抓取指令、结构化数据与链接。预览阶段无法实测的正式域名、搜索收录和 AI 引用在结论中注明。
3. 用 `reviewSiteVersion` 提交 `discoveryAudit`。报告记录 `reviewer`、`sourceHash`、`geo` 和 `seo` 两组观察。每组逐项填写 `page`、逐字 HTML `quote`、依据 `basis` 和实测结果 `observation`。SEO 观察还要写明该页预期 `indexing` 为 `index` 或 `exclude`。有阻断项时用 `changes_requested` 写明受影响的阶段、原文、修改要求与复查条件。
4. 通过后，由原有的 `beginSitesBuild(delivery="deploy", authoringMode="supplied")` 在收到发布指令时交付这份源码。新版、未复核版和在打包时发生变化的文件都会被拦下。OpenMaus 当前这个入口对接 Sites 私有部署，公开域名的访问控制由托管端管理。

运行发布关卡回归用例：

```powershell
$env:OPENMAUS_SITE_AGENT = '<安装后的 site-agent 目录>'
node --test integrations/site-agent/release-gate/release-gate.test.mjs
```

## 预览完成后自动审核与改稿

安装时将 `--geo-audit <geo-agent-mcp>/skills/geo-audit` 加到上述安装命令，使用含买家问题审核的 [geo-audit 版本](https://github.com/magicy565-web/geo-agent-mcp/commit/2a4076ddb16ec52e09e5f62f12f07bd41b1de340)。新启动的 site-agent 进程会加载接入。

在建站项目中调用 `configureBuyerAudit`，传入 `projectId`、`expectedRevision` 和该项目可公开使用的企业资料 `evidence`。开放诊断的初审只接收候选页面和这些资料。审核员自己识别影响选购的问题，记录优先级、买家会受到的影响、要修改的具体段落、页面与资料原句，以及验收条件。适合放行的页面可以直接通过。

复核会话重新读取新版，并核对初审发现的问题及原有 finding ID。关闭一项问题时须引用新版和企业资料两边的原文。已具备事实依据的项目可交给 Builder 先修，需要企业补充的信息保留在项目里。已有固定题组的项目继续同时传入 `questions` 和 `releaseBrief`。

项目需要可用的本机 Codex 登录和 Sites 作者。每次完成新预览都会触发独立审核。通过 `getReviewCoverage` 读取 `prepublishAudit.buyerAudit` 中的逐题答案、排序后的改稿要求、进度和错误信息。

审核员用新会话读候选页面和产品依据。可凭证据修正的问题会退回现有 Sites Builder，创建一次定向的本地预览改稿。新版由另一个新会话逐项核对原问题，引用新版原文并关闭原来的 finding ID。资料不足、修后仍冲突或需要原审核人处理时，项目保留退回意见。同一候选版本的所有 HTML 合计最多自动审查 180,000 个字符，超出时转交人工复核。排除运行错误后，可对当前修订再次调用 `buildPreview` 触发重试。

### KA 旅行竿验收

2026 年 12 月 6 日的预览测试中，Builder 仅改了 LEGEND 的一个段落，在展开长度旁补上 **63 cm packed (rod only)**。独立审核员用规格依据 L1 核对型号、数值和单位，并确认箱套、航司与库存条件仍保留，随后关闭初审的同一条问题。六题的完整回答数由 2 变为 1，两次审核对另一题中珀斯现货的判定不同。放行依据是原先的产品信息缺口得到修正。两次构建的交付类型均为预览。[查看逐版回执和原文差异](evidence/ka-travel-rods/repair.json)

在启用了自动审核的测试安装中复跑，可在已有的输出目录下得到新建的项目、改前和改后 HTML，以及两次审核回执。命令使用 `geo-agent-mcp` 中固定的六题与公开规格。

```powershell
$env:OPENMAUS_SITE_AGENT = '<已安装自动审核的 site-agent>'
node integrations/site-agent/release-gate/ka-preview-trial.mjs <geo-agent-mcp>/tests/fixtures/ka-travel-rods <测试输出目录>
node --test integrations/site-agent/release-gate/buyer-loop.test.mjs integrations/site-agent/release-gate/release-gate.test.mjs
```

### Brother QL-800 开放诊断验收

这一轮只提供了产品预览和制造商资料。审核员自行提出五个买家问题，按购买影响给出四项修改。Builder 修订后，独立审核员重新作答并核对原始发现。[查看优先级、前后页面、试验局限和复跑命令](evidence/ql800/comparison.md)

## 采购数据接入的独立模拟样例

这个接入示例为一款红色鞋生成单页采购预览。企业运营者在本机绑定项目、企业、公开厂名、款号、颜色和可展示字段。适配器通过企业 MCP 的 `query_verified_knowledge` 读取 `footwear.moq`，要求企业、款号、颜色和单位完全匹配。缺少当前已审核值时，重新生成的页面显示“红色款起订量待确认”。可编辑的询价草稿始终带入本页型号和颜色。颜色块是示意图。

## 用模拟资料运行

在仓库根目录用 Python 3.11+ 安装 `python -m pip install -e ".[agent,test]"`，准备 Node.js 24 和本机已有的 OpenMaus `site-agent` 安装目录。下面是 Windows 示例，替换为本机目录：

```powershell
$site = 'G:/OpenMausBot/site-agent'
$run = Join-Path $env:TEMP ('sim77-' + [guid]::NewGuid().ToString())
$projects = Join-Path $env:TEMP 'sim77-preview-projects'
python integrations/site-agent/demo.py --site-server "$site/server.mjs" --projects $projects --output $run
node integrations/site-agent/check-preview.mjs $site $run
```

脚本在独立的临时 SQLite 库建立虚构企业，以模拟员工身份录入并审核“SIM-77 红色款 120 双起订”。它先验证审核前的 MCP 查询为空，再创建一个新的本地 site-agent 项目。浏览器检查使用 site-agent 的 Chromium 测试工具，需要该工具可找到 Playwright 和 Chromium。输出 `result.json` 中的 `preview_url` 可在运行机器上打开。第二条命令检查两种屏宽，保存页面副本、截图和实际填写结果。

## 使用已有的受限授权

1. 在 site-agent 创建专用的空预览项目。由企业运营者准备本地的授权配置 `binding.json`，填写真实项目与企业 UUID，并确认选定的型号、颜色和字段可展示于这个站点。模拟用例的格式如下。
2. 为知识库 MCP 进程设置 `ENTERPRISE_KNOWLEDGE_API` 和 `ENTERPRISE_KNOWLEDGE_TOKEN`。令牌受众为 `<JWT_AUDIENCE>/knowledge`，限制到同一企业并包含 `footwear.moq`。适配器只将这两个变量传给知识查询子进程。site-agent 和浏览器无需持有该令牌。
3. 执行 `python integrations/site-agent/preview.py --binding binding.json --site-server <site-agent/server.mjs> --workspaces <专用工作区根目录> --projects <项目存储目录>`。数据变化时，用同一绑定再运行一次以生成当前草稿。既有修订是当时的快照。

```json
{
  "project_id": "<site-agent 项目 UUID>",
  "company_id": "<企业 UUID>",
  "factory": "模拟鞋厂",
  "field_id": "footwear.moq",
  "product": "SIM-77",
  "color": "red"
}
```

适配器使用 site-agent 的 `getProject`、`importSiteSource` 和 `buildPreview`，导入和构建时均检查项目修订号。只有新生成的 `public/` 目录会导入页面。相邻的私有 `evidence.json` 记录事实 ID、审核修订、字段适用范围、生成页面摘要和预览修订。预览地址仅监听本机，询价文本可复制到采购人员自己的沟通渠道。

本次模拟验收随附[页面审计](audit.md)、[独立复核](review.md)、[该修订实际返回的 HTML](evidence/sim77/served-page.txt)、[已审核的模拟事实](evidence/sim77/reviewed-fact.json)和[两种屏宽的浏览器结果](evidence/sim77/browser.json)。
