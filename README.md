# ClawHunt #2771 最小样品：招商商机表模型与迁移

任务编码：**S2-CRM-006**。ClawHunt 工单 #2771
（会员空间平台 · 招商商机表模型与迁移：阶段、预计首年金额与空间需求字段），
Stage ii 数据与权限底座 · 模块：CRM 核心对象。

本仓库是投标用的**最小可验证样品**：新建 `crm_opportunity` 表的
SQLAlchemy 模型 + 两条 Alembic 迁移 + 覆盖四条验收标准的单元测试。
全部用虚构测试数据，不出现任何真实客户名称与真实个人信息；
不连接任何真实数据库，验证只在临时 SQLite 文件上跑。

## 一键复跑

```bash
bash setup.sh
```

setup.sh 依次做三件事，任何一步失败都退出非零：

1. `scripts/verify_alembic.py`——临时 SQLite 上
`upgrade head / check / downgrade -1 / upgrade head`；
2. `pytest -q`——全量单元测试；
3. `sha256sum -c MANIFEST`——核对仓内文件清单。

实测结果（2026-11-27，Python 3.12.3，见 `evidence/` 原始日志）：

- Alembic 验证：PASS（upgrade head 成功、alembic check 零漂移、
  downgrade -1 成功、二次 upgrade head 成功）。
- pytest：19 passed。
- 变异自证：PASS（删输单原因 CHECK 约束后 AC2 测试变红，见下）。
- MANIFEST：全部文件 SHA256 核对通过。

## 表结构说明

### crm_opportunity（招商商机，本单新建）

| 列 | 类型 | 说明 |
|---|---|---|
| id | UUID（PK） | 主键 |
| org_id | UUID，非空 | 组织 |
| site_id | UUID，非空 | 会所 |
| company_id | UUID，非空，FK → crm_company.id | 客户公司 |
| lead_id | UUID，可空，FK → crm_lead.id | 来源线索 |
| name | String(100)，非空 | 商机名称 |
| owner_user_id | UUID，非空 | 负责人 |
| stage | String(20)，非空，默认 discovery | 阶段 |
| stage_changed_at | DateTime，可空 | 阶段变更时间 |
| expected_first_year_amount_fen | BigInteger，可空，>= 0 | 预计首年金额（分） |
| membership_tier | String(20)，可空 | 意向会籍档位 |
| space_type | String(20)，可空 | 空间需求类型 |
| seats_needed | Integer，可空，>= 0 | 需求工位数 |
| area_sqm | Numeric(8, 2)，可空，>= 0 | 需求面积（平方米） |
| expected_move_in_date | Date，可空 | 期望入驻日期 |
| expected_close_date | Date，可空 | 预计成交日期 |
| win_probability | SmallInteger，可空，0–100 | 赢率 |
| lost_reason | String(20)，可空 | 输单原因 |
| closed_at | DateTime，可空 | 关闭时间 |
| merged_into_id | UUID，可空，FK → crm_opportunity.id | 合并到的商机（自引用） |
| created_at / created_by / updated_at / deleted_at | — | 业务表通用字段（软删除） |

金额一律以“分”存整数。

### 阶段（stage，默认 discovery）

| 取值 | 中文 |
|---|---|
| discovery | 初步接洽 |
| site_visit | 实地带看 |
| proposal | 方案报价 |
| negotiation | 商务谈判 |
| won | 赢单 |
| lost | 输单 |

### 意向会籍档位（membership_tier）

复用 `crm/enums.py` 的 flex / standard / premium / strategic。
本样品没有真实的 `crm` 包，`src/enums.py` 是同一组取值的接口桩，
落库时换成真实的 `crm/enums.py` 即可，取值本身不变。

### 空间需求类型（space_type）

| 取值 | 中文 |
|---|---|
| hot_desk | 流动工位 |
| fixed_desk | 固定工位 |
| private_office | 独立办公室 |
| suite | 套间或整层 |

### 输单原因（lost_reason）

| 取值 | 中文 |
|---|---|
| price | 价格 |
| location | 位置 |
| space | 空间不符 |
| competitor | 选择竞品 |
| timing | 时间不合适 |
| other | 其他 |

### 约束

- `ck_opportunity_lost_reason`：stage = 'lost' 时 lost_reason 非空（AC2）。
- `ck_opportunity_amount_nonneg`：预计首年金额 >= 0，负数被拒绝（AC3）。
- `ck_opportunity_win_probability`：赢率在 0 到 100 之间。
- `ck_opportunity_seats_nonneg` / `ck_opportunity_area_nonneg`：
  需求工位数 / 需求面积 >= 0。
- 四组枚举取值检查：stage、membership_tier、space_type、lost_reason。

### 索引（任务描述逐字）

- `ix_opportunity_org_stage_close`：(org_id, stage, expected_close_date)。
- `ix_opportunity_org_owner_stage`：(org_id, owner_user_id, stage)。
- `ix_opportunity_org_company`：(org_id, company_id)。

### 桩表与补建外键（AC4）

`crm_company`、`crm_lead`、`crm_interaction` 是最小桩表（只含业务表
通用字段加一个名称/摘要列），代表由更早的 S2-CRM 工单建的表，
由迁移 0001 创建。迁移 0002 给它们补建两条外键：

- `crm_interaction.opportunity_id` → `crm_opportunity.id`
 （`fk_crm_interaction_opportunity_id_crm_opportunity`）。
- `crm_lead.converted_opportunity_id` → `crm_opportunity.id`
  （`fk_crm_lead_converted_opportunity_id_crm_opportunity`）。

downgrade -1 后两条外键列消失，桩表本身仍在。

## 验收标准逐条对照

1. upgrade / downgrade 往返成功，alembic check 零漂移——
   `tests/test_ac1_alembic.py`（3 项）+ `scripts/verify_alembic.py`。
2. stage=lost 且 lost_reason 为空的记录被 CHECK 拒绝——
   `tests/test_ac2_lost_reason.py`（5 项）：无原因输单插入被拒、
   有原因输单可保存、赢单无原因可保存、其余四阶段无原因可保存、
   改为输单无原因更新被拒。
3. expected_first_year_amount_fen 列类型为 bigint，写入负数被拒绝——
   `tests/test_ac3_amount_bigint.py`（5 项）：列类型断言 BigInteger
   且实测类型名 BIGINT、-1 与 -3,000,000,000 被拒、0 可保存、
   3,000,000,000 分（超 int32 上限）往返。
4. 两条补建外键在 upgrade 后存在、downgrade 后移除——
   `tests/test_ac4_foreign_keys.py`（6 项）：外键存在核对（约束列 +
   指向表）、外键名核对、downgrade 后列与外键消失、重升后外键恢复、
   指向不存在商机的互动记录被拒、线索转化链接往返。

## 变异自证

`scripts/mutation_check.py`：A 相原迁移全量 pytest 通过；B 相删掉
迁移 0002 里的 `ck_opportunity_lost_reason` CHECK 约束后，
AC2 测试变红；C 相原迁移重跑全量通过；变异前后迁移文件 SHA256
一致。原始输出见 `evidence/mutation-check-20261127.log`。

## 落库说明

- 本样品的交付物对应任务描述的 `crm/models/opportunity.py`
  （本仓 `src/models.py`）、Alembic 迁移脚本、约束测试、README
  字段与阶段说明。落库时把 `src/models.py` 的 `CrmOpportunity`
  移到 `crm/models/opportunity.py`，把 `src/enums.py` 的
  `MEMBERSHIP_TIERS` 换成真实的 `crm/enums.py`。
- 真实库里 `crm_company` / `crm_lead` / `crm_interaction` 三张表
  已经存在：落库时只执行迁移 0002，不执行 0001。
- 验证在临时 SQLite 上跑；PostgreSQL 16 实测（upgrade、CHECK
  约束、两条外键、索引）在中标后集成环境里补。BigInteger 在
  PostgreSQL 上即 BIGINT，与 SQLite 实测类型名一致。
- 依赖：无。其他工单的接口先用接口桩或 mock，本单不依赖任何
  外部接口。

## 已知边界

- `lead_id` 与 `company_id`、`merged_into_id` 的外键在样品里指向
  桩表或自引用；真实库里的 `crm_company` 表结构以更早的 S2-CRM
  工单为准，本样品不改动它。
- `stage_changed_at` 由业务层在阶段变更时写，本样品的模型不自动
  维护它（任务描述没要求自动维护）。
- `win_probability` 与 `stage` 之间没有联动校验（例如 won 是否
  必须 100）：任务描述没提，本样品不加。
- `crm_lead` 与 `crm_opportunity` 之间存在天然的循环外键
  （商机指向来源线索，线索又指向转化成的商机）：这是任务描述
  本身的设计，PostgreSQL 上没有问题；写入顺序是先建线索、再建
  商机、最后回填 `converted_opportunity_id`（测试
  `test_lead_converted_opportunity_link_roundtrips` 即按此顺序）。
  SQLAlchemy 在建表排序时会报一次 SAWarning（见
  `evidence/alembic-20261127.log`），不影响迁移与 `alembic check`
  零漂移。
