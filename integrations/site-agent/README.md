# site-agent 采购产品页预览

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
