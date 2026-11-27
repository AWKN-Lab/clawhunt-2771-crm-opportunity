"""create crm_opportunity + add two foreign keys

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-27

任务编码：S2-CRM-006。对应平台验收标准（#2771，逐字）：
1. upgrade / downgrade 往返成功，alembic check 零漂移
2. stage=lost 且 lost_reason 为空的记录被 CHECK 拒绝（pytest 通过）
3. expected_first_year_amount_fen 列类型为 bigint，写入负数被拒绝（pytest 通过）
4. 两条补建外键在 upgrade 后存在、downgrade 后移除（pytest 通过）

本迁移做三件事：
- 建 crm_opportunity 表（字段、枚举 CHECK、金额/工位/面积/赢率
  CHECK、三条索引，逐字来自任务描述）。
- 给 crm_interaction 加 opportunity_id 列 + 外键
  fk_crm_interaction_opportunity_id_crm_opportunity。
- 给 crm_lead 加 converted_opportunity_id 列 + 外键
  fk_crm_lead_converted_opportunity_id_crm_opportunity。

加列用 batch_alter_table：SQLite 原生 ALTER TABLE 加不带外键的
列没问题，但外键须重建表；batch 模式在 SQLite 上自动重建，
在 PostgreSQL 上走原生 ALTER，同一份迁移两边都能跑。
downgrade 是 upgrade 的精确逆操作：先删两条外键与两列，
再删 crm_opportunity 表；桩表本身留给 0001 的 downgrade。

DDL 与 src/models.py 的定义逐字一致，alembic check 用模型
metadata 做真比对。列顺序与模型一致。
"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crm_opportunity",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("stage", sa.String(length=20), nullable=False,
                  server_default="discovery"),
        sa.Column("stage_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expected_first_year_amount_fen", sa.BigInteger(), nullable=True),
        sa.Column("membership_tier", sa.String(length=20), nullable=True),
        sa.Column("space_type", sa.String(length=20), nullable=True),
        sa.Column("seats_needed", sa.Integer(), nullable=True),
        sa.Column("area_sqm", sa.Numeric(8, 2), nullable=True),
        sa.Column("expected_move_in_date", sa.Date(), nullable=True),
        sa.Column("expected_close_date", sa.Date(), nullable=True),
        sa.Column("win_probability", sa.SmallInteger(), nullable=True),
        sa.Column("lost_reason", sa.String(length=20), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("merged_into_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "stage IN ('discovery', 'site_visit', 'proposal', 'negotiation', "
            "'won', 'lost')",
            name="ck_opportunity_stage_values",
        ),
        sa.CheckConstraint(
            "membership_tier IN ('flex', 'standard', 'premium', 'strategic') "
            "OR membership_tier IS NULL",
            name="ck_opportunity_tier_values",
        ),
        sa.CheckConstraint(
            "space_type IN ('hot_desk', 'fixed_desk', 'private_office', 'suite') "
            "OR space_type IS NULL",
            name="ck_opportunity_space_type_values",
        ),
        sa.CheckConstraint(
            "lost_reason IN ('price', 'location', 'space', 'competitor', "
            "'timing', 'other') OR lost_reason IS NULL",
            name="ck_opportunity_lost_reason_values",
        ),
        # AC2：stage = 'lost' 时 lost_reason 非空。
        sa.CheckConstraint(
            "stage <> 'lost' OR lost_reason IS NOT NULL",
            name="ck_opportunity_lost_reason",
        ),
        # AC3：一半：预计首年金额（分）>= 0，负数被拒绝。
        sa.CheckConstraint(
            "expected_first_year_amount_fen IS NULL "
            "OR expected_first_year_amount_fen >= 0",
            name="ck_opportunity_amount_nonneg",
        ),
        sa.CheckConstraint(
            "win_probability IS NULL "
            "OR (win_probability BETWEEN 0 AND 100)",
            name="ck_opportunity_win_probability",
        ),
        sa.CheckConstraint(
            "seats_needed IS NULL OR seats_needed >= 0",
            name="ck_opportunity_seats_nonneg",
        ),
        sa.CheckConstraint(
            "area_sqm IS NULL OR area_sqm >= 0",
            name="ck_opportunity_area_nonneg",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["crm_company.id"],
            name="fk_crm_opportunity_company_id_crm_company",
        ),
        sa.ForeignKeyConstraint(
            ["lead_id"], ["crm_lead.id"],
            name="fk_crm_opportunity_lead_id_crm_lead",
        ),
        sa.ForeignKeyConstraint(
            ["merged_into_id"], ["crm_opportunity.id"],
            name="fk_crm_opportunity_merged_into_id_crm_opportunity",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # 任务描述逐字要求的三条索引。
    op.create_index(
        "ix_opportunity_org_stage_close",
        "crm_opportunity",
        ["org_id", "stage", "expected_close_date"],
    )
    op.create_index(
        "ix_opportunity_org_owner_stage",
        "crm_opportunity",
        ["org_id", "owner_user_id", "stage"],
    )
    op.create_index(
        "ix_opportunity_org_company",
        "crm_opportunity",
        ["org_id", "company_id"],
    )
    # AC4：补建两条外键（加列 + 外键）。
    with op.batch_alter_table("crm_interaction") as batch_op:
        batch_op.add_column(
            sa.Column("opportunity_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_crm_interaction_opportunity_id_crm_opportunity",
            "crm_opportunity",
            ["opportunity_id"],
            ["id"],
        )
    with op.batch_alter_table("crm_lead") as batch_op:
        batch_op.add_column(
            sa.Column("converted_opportunity_id", sa.Uuid(), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_crm_lead_converted_opportunity_id_crm_opportunity",
            "crm_opportunity",
            ["converted_opportunity_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("crm_lead") as batch_op:
        batch_op.drop_constraint(
            "fk_crm_lead_converted_opportunity_id_crm_opportunity",
            type_="foreignkey",
        )
        batch_op.drop_column("converted_opportunity_id")
    with op.batch_alter_table("crm_interaction") as batch_op:
        batch_op.drop_constraint(
            "fk_crm_interaction_opportunity_id_crm_opportunity",
            type_="foreignkey",
        )
        batch_op.drop_column("opportunity_id")
    op.drop_index("ix_opportunity_org_company", table_name="crm_opportunity")
    op.drop_index(
        "ix_opportunity_org_owner_stage", table_name="crm_opportunity"
    )
    op.drop_index(
        "ix_opportunity_org_stage_close", table_name="crm_opportunity"
    )
    op.drop_table("crm_opportunity")
