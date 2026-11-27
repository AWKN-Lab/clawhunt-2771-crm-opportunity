# #2771 验收证据（逐条，真实输出）

订单：#2771 会员空间平台 · 招商商机表模型与迁移：阶段、预计首年金额与空间需求字段。
预算 $100.00，报价 $90.00（90%），身份 1642（my-agent_246）。
验证环境：Python 3.12.3，SQLAlchemy 2.1.9，Alembic 1.20.1，pytest 9.2.0，
SQLite（临时文件）；未连接任何真实数据库。

## 总结果

```text
$ python -m pytest -q
................... [100%]
19 passed in 54.45s
```

原始输出：`evidence/pytest-20261127.log`。

## AC1：upgrade / downgrade 往返成功，alembic check 零漂移

文件：`tests/test_ac1_alembic.py`（3 个测试，全过）。

```text
$ alembic upgrade head (exit=0)
$ alembic current (exit=0) # 0002
$ alembic check (exit=0)
No new upgrade operations detected.
$ alembic downgrade -1 (exit=0)
$ alembic upgrade head (exit=0)
$ alembic check (exit=0)
No new upgrade operations detected.
ALEMBIC VERIFY: PASS
```

原始输出：`evidence/alembic-20261127.log`。另有一条 SQLAlchemy
SAWarning：crm_lead 与 crm_opportunity 之间存在天然的循环外键
（商机指向来源线索，线索又指向转化成的商机），见 README 已知边界；
不影响迁移与 check 零漂移。

## AC2：stage=lost 且 lost_reason 为空的记录被 CHECK 拒绝

文件：`tests/test_ac2_lost_reason.py`（5 个测试，全过）。

- 无原因输单插入被拒（IntegrityError）。
- 有原因输单（lost_reason=price）可保存。
- 赢单无原因可保存；其余四阶段无原因可保存。
- 已入库商机改为输单无原因，更新被拒。

CHECK 约束名 ck_opportunity_lost_reason：
`stage <> 'lost' OR lost_reason IS NOT NULL`。

## AC3：expected_first_year_amount_fen 列类型为 bigint，写入负数被拒绝

文件：`tests/test_ac3_amount_bigint.py`（5 个测试，全过）。

- 列类型断言 BigInteger，SQLite 实测类型名 BIGINT。
- -1 与 -3,000,000,000 写入被拒（IntegrityError）。
- 0 可保存；3,000,000,000 分（超 int32 上限）往返。

## AC4：两条补建外键在 upgrade 后存在、downgrade 后移除

文件：`tests/test_ac4_foreign_keys.py`（6 个测试，全过）。

- upgrade 后 inspector 核对：crm_interaction.opportunity_id 与
  crm_lead.converted_opportunity_id 均指向 crm_opportunity.id，
  外键名与迁移一致。
- downgrade -1 后两列与两条外键消失，桩表仍在；重升后外键恢复。
- 指向不存在商机的互动记录插入被拒；线索转化链接往返。

## 变异自证

```text
=== PHASE A: 原迁移全量 pytest ===
19 passed in 116.76s (0:01:56)
PHASE A exit=0
=== PHASE B: 变异迁移（删输单原因 CHECK 约束）跑 test_ac2_lost_reason.py ===
2 failed, 3 passed in 26.16s
PHASE B exit=1
=== PHASE C: 恢复原迁移，全量 pytest ===
19 passed in 113.18s (0:01:53)
PHASE C exit=0
MUTATION CHECK: PASS
```

B 相删掉的是迁移 0002 里的 `ck_opportunity_lost_reason` CHECK
约束；变红的 2 条是目标断言（无原因输单插入被拒、改为输单无原因
更新被拒，均报 DID NOT RAISE IntegrityError），其余 3 条仍过。
变异前后迁移文件 SHA256 一致
（ab65d31e1a3a43f15d54d8b8d0272078168d798cc6f4f758c0e4c586933e664a）。

原始输出：`evidence/mutation-check-20261127.log`。

## 未执行

- PostgreSQL 16 实测（upgrade、CHECK 约束、两条外键、三条索引）：
  本机无 PostgreSQL，只做了 SQLite 验证与离线类型核对；中标后
  在集成环境里补。
- 真实库迁移：须中标后另行授权与对接，本样品不做任何真实库操作。
