# 制造企业知识库模拟验收

这个试点要回答一个采购问题：给定企业、产品和订单条件，下游 Agent 能拿到哪些经企业确认的事实？用例覆盖三家虚构鞋厂和三家虚构石材厂。原始样例在 `tests/fixtures/manufacturing/`。行业包是待行业人员评审的采购知识草案。

## 运行

在仓库根目录、Python 3.11 或更高版本的虚拟环境中执行：

```sh
python -m pip install -e ".[test,agent]"
python -m pytest -q tests/test_manufacturing_pilot.py
```

测试逐家通过 HTTP 创建企业、上传 UTF-8 资料，执行采集 worker，再查询访谈、提交回答和审核。测试用临时 SQLite、内存对象存储和进程内任务派发。另一个用例通过标准 MCP 客户端启动独立的 stdio 服务，并读取同一个 HTTP API 的审核结果。

部署到现有服务时先运行 `alembic upgrade head`。生产链路使用原有 PostgreSQL、对象存储和任务队列。PDF、Office、图片和音频使用 Docling 服务及相应的解析、OCR 或语音模型。Compose 的解析镜像在官方 CPU 镜像上补齐 Whisper 和 FFmpeg。首次运行需要下载模型，离线部署应提前准备模型缓存。UTF-8 文本和 Markdown 保留原始行号。

五种二进制样例位于 `tests/fixtures/manufacturing/media/`。其中 WAV 为英文合成语音。设置 `DOCLING_SERVE_URL` 指向已启动的 Docling 服务，并设置 `RUN_DOCLING_MEDIA=1` 后运行 `python -m pytest -q tests/test_manufacturing_pilot.py -k live_media`。用例逐一上传文件，核对解析出的数值或语音关键词，并校验下载的原件与上传内容逐字节一致。

## 一次访谈如何进行

下面的相对路径均在 `/api/v1` 下，`{company}` 是注册企业返回的 UUID。

注册时还可以提供 `product`、`product_category`、`application` 和 `export_markets`。服务用产品类别辅助识别行业，保留企业申报的原值，交给相应岗位复核。石材厚度等量值按知识包统一单位，原件和原话中仍可看到企业使用的单位。

1. 创建企业，可填写 `industry`。上传资料到 `POST /companies/{company}/sources`。系统先使用登记行业，否则从资料中的行业和品类词识别。出现多个行业或识别不到时，资料仍保留。经核对后调用 `PUT /companies/{company}/knowledge/industry?industry=footwear`，再对原资料调用 `POST /companies/{company}/knowledge/extract/{source_id}`。
2. 用 `GET /companies/{company}/knowledge/history` 查看提取候选。自动提取识别中英文字段、双列表格及行业包声明的分类和应用。对叙述性资料，采集 Agent 可提交 `POST /companies/{company}/knowledge/candidates`，提供 `field_id, scope, answer, source_id, artifact_id, line, quote`。服务核对保存的那一版解析文件和引文位置。数字、单位和适用范围一起保存。
3. 用 `GET /companies/{company}/knowledge/interview?product=RUN-01&owner=sales&limit=5` 取一批问题。返回字段、优先级、岗位、证据要求和中英文提问。可按 `missing`、`conflict`、`expired` 或 `unverified` 过滤，可用 `offset` 翻页。访谈 Agent 将问题交给相应负责人。
4. 员工向 `POST /companies/{company}/knowledge/answers` 提交回答，例如 `{"field_id":"footwear.moq","scope":{"product":"RUN-01","color":"red"},"answer":"120 pairs"}`。回答生成待审候选，保留问题、答复和答复人。
5. 有该字段审核岗位的员工向 `POST /companies/{company}/knowledge/reviews` 提交 `proposal`、`decision`（approve 或 reject）、`expected_revision`、`evidence_type` 及 `reason`。确认之前先核对同字段同范围的所有候选。确认其中一项会解决该范围内当前的冲突。重复发送同一审核返回同一修订；若他人已写入新修订，刷新后重新核对。纠错以新候选加审核的方式保留双方记录。
6. 从候选证据里的 `source_id` 获取原件：`GET /sources/{source_id}/original`。解析引文使用 `GET /sources/{source_id}/artifact?artifact_id={artifact_id}` 返回的 Markdown，按记录的行号定位。SHA-256 对应上传原件。访谈证据按答复人、原话和修订号回溯。

例如，鞋厂的新材料将同款同色 MOQ 从 300 双改为 360 双时，原确认记录仍可在历史中查到。冲突期间授权查询会暂时撤下这一范围的 MOQ。业务负责人复核新材料并确认后，查询才返回 360 双。石材厂的厚度按产品和批次区分，两个批次可以分别保有自己的确认值。

## 授权给下游 Agent

企业员工使用平台签发的常规 API 令牌，含 `tenant_id`、`company_id`、`actor_type=employee` 和其真实岗位 `roles`。沿用 V0.2 的租户级身份用于租户管理，租户内有多家企业时，给企业员工签发限定企业的令牌。

安装 `.[agent]` 后，在 MCP 客户端注册 stdio 命令 `enterprise-knowledge-mcp`。给该进程设置两个环境变量：

- `ENTERPRISE_KNOWLEDGE_API` 指向可信服务，例如本地测试的 `http://127.0.0.1:8000/api/v1`。远程连接使用 HTTPS。
- `ENTERPRISE_KNOWLEDGE_TOKEN` 使用独立受众 `<JWT_AUDIENCE>/knowledge`，含常规签名、签发者、有效期、主体、租户、唯一的 `company_id`，以及显式授权的字段数组 `fields`，例如 `["footwear.moq"]`。

调用 `query_verified_knowledge(field_id="footwear.moq")`。结果包含适用范围、数值和单位、事实 ID、审核修订号和知识包版本。无权限、待确认、存在冲突或已过复核周期的值均不会出现在结果中。企业原件、问答和审核记录仅通过员工或租户管理接口提供。

## 行业包与真实试点

2026-12-06 的模拟验收在 Python 3.12 上通过全部 32 项测试，包含本机 Docling Serve 1.41.0 的五种格式。报价单的 PDF、Word 和 PNG 均取到 240 双，Excel 取到厚度 20 mm，英文合成访谈取到地面铺装用途。另在 PostgreSQL 16.2 实测升级、回退、再升级，并发重试三次相同的回答和审核分别只生成一条修订。完整 Docker Compose 部署、生产对象存储与队列、真实员工访谈仍待环境验收。

`app/knowledge/packs/active.json` 指向各包的活动版本。共享包有 7 个字段，鞋类和天然石材各有 20 个字段和 20 个双语访谈主题。包内声明采购价值、适用范围、类型与单位、优先级、证据、审核岗位和更新周期。变更标准时新增版本文件，经人工评审后更新活动版本，保留旧版本供历史记录复核。私有资料、报价、原始音频以及企业答复保存在企业私有存储和数据库中。

真实验收仍需每个行业至少三家授权企业，并请行业专家复核字段、适用范围、证据强度和访谈措辞。试点时应分别记录资料解析能否保留关键原文、Agent 首轮遗漏了哪些采购条件，以及经过几轮访谈才获得可用的已审核答案。
