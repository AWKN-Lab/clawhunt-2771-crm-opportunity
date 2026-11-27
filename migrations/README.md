# 迁移说明

本样品有两条迁移：

- `migrations/versions/0001_create_crm_stubs.py`：建三张最小桩表
  `crm_company`、`crm_lead`、`crm_interaction`（只含业务表通用字段
  加一个名称/摘要列），代表由更早的 S2-CRM 工单建的表。落库到真实
  库时本迁移不应执行——真实库里这三张表已经存在。
- `migrations/versions/0002_create_crm_opportunity.py`：建
  `crm_opportunity` 表（全部业务字段、9 条 CHECK 约束、三条索引、
  三条外键），并给 `crm_interaction` 补 `opportunity_id` 列 +
  外键、给 `crm_lead` 补 `converted_opportunity_id` 列 + 外键
  （AC4 的两条补建外键）。加列用 batch_alter_table：SQLite 上
  自动重建表，PostgreSQL 上走原生 ALTER，同一份迁移两边都能跑。

验证只在临时 SQLite 文件上跑（`ALEMBIC_SQL_URL` 指向临时文件），
不连接任何真实数据库：

```bash
export ALEMBIC_SQL_URL="sqlite:////tmp/2771-check.db"
alembic -c migrations/alembic.ini upgrade head
alembic -c migrations/alembic.ini check      # 零漂移
alembic -c migrations/alembic.ini downgrade -1
alembic -c migrations/alembic.ini upgrade head
```

一键跑全部验证见 `scripts/verify_alembic.py`，原始输出见
`evidence/alembic-20261127.log`。

落库到现有数据库（PostgreSQL）时：只执行 0002（0001 的三张桩表
真实库里已有）；真实库迁移须中标后另行授权与对接，本样品不做
任何真实库操作。
