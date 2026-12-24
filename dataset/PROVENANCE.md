# 版本与来源说明（PROVENANCE）

## 1. 生成信息

| 项 | 值 |
|---|---|
| 数据集名称 | AgentOS 27 算子十层拓扑台账（本地骨架） |
| 生成日期 | 2026-12-24 |
| 时区 | Asia/Shanghai (UTC+08:00) |
| 本地生成，远端发布 | 否（`published_to_remote: false`） |
| 记录数 | 27 |

## 2. 本地来源文件（绝对路径）

| 角色 | 绝对路径 |
|---|---|
| 算子事实源 seed（唯一台账来源） | `/home/user/Doubao/chats/38460135910755330/agentos-project/registry_seed/operators_27.json` |
| 技术白皮书（背景参考） | `/home/user/Doubao/chats/38460135910755330/火斗云智AIOS-AgentOS-技术白皮书-V1.0.md` |
| 算子规格手册（规格参考） | `/home/user/ZONGYUAN-ROOT/03_文档资产/知识库/OPERATOR-27-SPEC.md` |
| 既有数据湖卡片样式参考（license 口径） | `/home/user/ZONGYUAN-ROOT/07_魔搭数据湖-PUBLIC-CORPUS/README.md` |

## 3. Seed 版本与派生口径

- Seed 顶层元数据（`schema_version`、`generated_at`、`timezone`、`brand`、`status_taxonomy`、`mode_convention`、`topology`、`layers`）整体复制进 `registry/operators_registry.json`；`operators` 数组逐条镜像，字段集合保持一致：
  `id, code, name_zh, layer, description, depends_on, status, modes, input_schema, output_schema, local_state, blocking_reason`。
- 派生规则：不新增、不删除、不重命名 seed 字段；不引入第二份分叉台账；样例（`samples/`）与夹具（`fixtures/`）为在 seed 契约约束下生成的合成演示数据，不回写 seed。
- Schema 文件（`schema/operator_record.schema.json`）由 seed 记录结构归纳得到，枚举取值与 seed 实际状态集合对齐。

## 4. 版本历史（占位表；本地骨架尚无远端版本）

| 版本 | 日期 (Asia/Shanghai) | 变更摘要 | 远端 commit / release |
|---|---|---|---|
| local-0.1.0 | 2026-12-24 | 本地骨架：27 条算子注册表、记录 Schema、分层合成样例、夹具、卡片与合规文档；未发布远端 | 无（未创建远端仓库，不存在 commit） |

## 5. 远端发布声明（禁止误读）

- 本数据集**未发布**到 ModelScope、AtomGit、Gitee、GitHub 或官网任何远端位置。
- 当前不存在远端数据集 ID、远端分支、commit 哈希或 release tag；上表“远端 commit / release”一列保持为空。
- 后续若执行发布，须按 `REMOTE-PUBLISH-MANIFEST.md` 的步骤与人工确认口径推进，并在本表追加对应版本记录。
