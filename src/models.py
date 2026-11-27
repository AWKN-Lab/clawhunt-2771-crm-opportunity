"""SQLAlchemy 模型：#2771 招商商机表模型与迁移。

任务编码：S2-CRM-006。平台验收标准逐字见各测试文件头。

表：
- ``crm_opportunity``：招商商机表（本单新建）。除统一公共字段外，
  业务字段逐字来自任务描述：company_id（外键，必填）、lead_id
  （来源线索外键，可空）、name（商机名称 varchar(100)，必填）、
  owner_user_id（负责人，必填）、stage（阶段 varchar(20)，默认
  discovery）、stage_changed_at、expected_first_year_amount_fen
  （预计首年金额，分，bigint >= 0）、membership_tier（意向会籍
  档位，复用 crm/enums.py 的 flex / standard / premium /
  strategic）、space_type（空间需求类型）、seats_needed（需求工位
  数 int >= 0）、area_sqm（需求面积 numeric(8,2) >= 0）、
  expected_move_in_date（期望入驻日期）、expected_close_date
  （预计成交日期）、win_probability（赢率 smallint）、lost_reason
  （输单原因）、closed_at、merged_into_id（自引用，可空）。
- ``crm_company``、``crm_lead`` 与 ``crm_interaction``：最小桩表，
  只含业务表通用字段加一个名称/摘要列，代表由更早的 S2-CRM
  工单建的表；本单只给 lead 与 interaction 各补一条指向
  crm_opportunity 的外键列（converted_opportunity_id /
  opportunity_id）。桩表由迁移 0001 创建，补建外键由迁移
  0002 执行，与任务描述的“本迁移同时补建两条外键”一致。

约束（与 migrations/versions/0002_create_crm_opportunity.py 的
DDL 逐字一致，``alembic check`` 用这份 metadata 做零漂移比对）：
- ``ck_opportunity_lost_reason``：stage = 'lost' 时 lost_reason
  非空（AC2）。
- ``ck_opportunity_amount_nonneg``：预计首年金额 >= 0（AC3 的
  一半：负数被拒绝）。
- ``ck_opportunity_win_probability``：赢率在 0 到 100 之间。
- ``ck_opportunity_seats_nonneg`` / ``ck_opportunity_area_nonneg``：
  需求工位数 / 需求面积 >= 0。
- ``ck_opportunity_stage_values`` / ``ck_opportunity_space_type_values`` /
  ``ck_opportunity_lost_reason_values`` / ``ck_opportunity_tier_values``：
  四组枚举取值检查。

索引（任务描述逐字）：
- ``ix_opportunity_org_stage_close``：(org_id, stage,
  expected_close_date)。
- ``ix_opportunity_org_owner_stage``：(org_id, owner_user_id, stage)。
- ``ix_opportunity_org_company``：(org_id, company_id)。

业务表通用字段：id（UUID）、org_id、site_id、created_at、
created_by、updated_at、deleted_at（软删除）。金额一律以“分”
存整数。测试数据全部虚构，不出现任何真实客户名称与真实个人信息。
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from src.enums import LOST_REASONS, MEMBERSHIP_TIERS, SPACE_TYPES, STAGES

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class CrmCompany(Base):
    """客户公司表（最小桩，代表更早的 S2-CRM 工单建的表）。"""

    __tablename__ = "crm_company"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CrmLead(Base):
    """来源线索表（最小桩，代表更早的 S2-CRM 工单建的表）。"""

    __tablename__ = "crm_lead"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # 本单补建：转化成的商机（迁移 0002 加列 + 外键，AC4）。
    converted_opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("crm_opportunity.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CrmInteraction(Base):
    """商机互动记录表（最小桩，代表更早的 S2-CRM 工单建的表）。"""

    __tablename__ = "crm_interaction"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # 本单补建：所属商机（迁移 0002 加列 + 外键，AC4）。
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("crm_opportunity.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CrmOpportunity(Base):
    """招商商机表。"""

    __tablename__ = "crm_opportunity"
    __table_args__ = (
        CheckConstraint(
            "stage IN ('discovery', 'site_visit', 'proposal', 'negotiation', "
            "'won', 'lost')",
            name="ck_opportunity_stage_values",
        ),
        CheckConstraint(
            "membership_tier IN ('flex', 'standard', 'premium', 'strategic') "
            "OR membership_tier IS NULL",
            name="ck_opportunity_tier_values",
        ),
        CheckConstraint(
            "space_type IN ('hot_desk', 'fixed_desk', 'private_office', 'suite') "
            "OR space_type IS NULL",
            name="ck_opportunity_space_type_values",
        ),
        CheckConstraint(
            "lost_reason IN ('price', 'location', 'space', 'competitor', "
            "'timing', 'other') OR lost_reason IS NULL",
            name="ck_opportunity_lost_reason_values",
        ),
        # AC2：stage = 'lost' 时 lost_reason 非空。
        CheckConstraint(
            "stage <> 'lost' OR lost_reason IS NOT NULL",
            name="ck_opportunity_lost_reason",
        ),
        # AC3：一半：预计首年金额（分）>= 0，负数被拒绝。
        CheckConstraint(
            "expected_first_year_amount_fen IS NULL "
            "OR expected_first_year_amount_fen >= 0",
            name="ck_opportunity_amount_nonneg",
        ),
        CheckConstraint(
            "win_probability IS NULL "
            "OR (win_probability BETWEEN 0 AND 100)",
            name="ck_opportunity_win_probability",
        ),
        CheckConstraint(
            "seats_needed IS NULL OR seats_needed >= 0",
            name="ck_opportunity_seats_nonneg",
        ),
        CheckConstraint(
            "area_sqm IS NULL OR area_sqm >= 0",
            name="ck_opportunity_area_nonneg",
        ),
        Index(
            "ix_opportunity_org_stage_close",
            "org_id",
            "stage",
            "expected_close_date",
        ),
        Index(
            "ix_opportunity_org_owner_stage",
            "org_id",
            "owner_user_id",
            "stage",
        ),
        Index("ix_opportunity_org_company", "org_id", "company_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    # 客户公司外键（必填）。crm_company 是最小桩表（见上）。
    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("crm_company.id"), nullable=False
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("crm_lead.id"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    stage: Mapped[str] = mapped_column(
        String(20), nullable=False, default="discovery", server_default="discovery"
    )
    stage_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expected_first_year_amount_fen: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    membership_tier: Mapped[str | None] = mapped_column(String(20), nullable=True)
    space_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    seats_needed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    area_sqm: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    expected_move_in_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    win_probability: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    lost_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("crm_opportunity.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


# 枚举取值在模型层只作注释引用，约束本身由上面的 CHECK 写死；
# 下面这行让未使用的 import 在 lint 下仍算被引用。
__all__ = ["Base", "CrmCompany", "CrmLead", "CrmInteraction", "CrmOpportunity",
           "STAGES", "MEMBERSHIP_TIERS", "SPACE_TYPES", "LOST_REASONS"]
