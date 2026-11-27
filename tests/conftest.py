"""pytest 配置：仓根进 sys.path；Alembic 与临时 SQLite 夹具。

每个测试用全新的临时 SQLite 文件：先 ``alembic upgrade head`` 建库，
再用 SQLAlchemy 会话操作；结束时关闭连接并删除文件。
外键用 PRAGMA foreign_keys=ON 打开（SQLite 默认不强制外键），
否则 crm_opportunity.company_id / lead_id 的外键测不到。
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from datetime import date

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.models import CrmCompany, CrmInteraction, CrmLead, CrmOpportunity  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALEMBIC_INI = os.path.join(ROOT, "migrations", "alembic.ini")

# 虚构数据：固定 UUID 与名称，不含任何真实客户信息。
ORG_A = uuid.UUID("11111111-1111-4111-8111-111111111111")
SITE_A = uuid.UUID("33333333-3333-4333-8333-333333333333")
OWNER_A = uuid.UUID("55555555-5555-4555-8555-555555555555")
OWNER_B = uuid.UUID("66666666-6666-4666-8666-666666666666")


def run_alembic(*args: str, db_path: str) -> subprocess.CompletedProcess:
    """在仓根跑 alembic CLI，数据库指向临时 SQLite 文件。返回 CompletedProcess。"""
    env = dict(os.environ, ALEMBIC_SQL_URL=f"sqlite:///{db_path}")
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", ALEMBIC_INI, *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def make_company(
    org_id: uuid.UUID = ORG_A,
    site_id: uuid.UUID = SITE_A,
    name: str = "虚构科技公司甲",
) -> CrmCompany:
    """一家虚构客户公司。名称为虚构值。"""
    return CrmCompany(org_id=org_id, site_id=site_id, name=name)


def make_lead(
    org_id: uuid.UUID = ORG_A,
    site_id: uuid.UUID = SITE_A,
    name: str = "虚构线索甲",
) -> CrmLead:
    """一条虚构来源线索。名称为虚构值。"""
    return CrmLead(org_id=org_id, site_id=site_id, name=name)


def make_opportunity(
    company_id: uuid.UUID,
    org_id: uuid.UUID = ORG_A,
    site_id: uuid.UUID = SITE_A,
    lead_id: uuid.UUID | None = None,
    name: str = "虚构商机甲",
    owner_user_id: uuid.UUID = OWNER_A,
    stage: str = "discovery",
    expected_first_year_amount_fen: int | None = 1200000,
    membership_tier: str | None = "standard",
    space_type: str | None = "private_office",
    seats_needed: int | None = 12,
    area_sqm: float | None = 120.50,
    expected_move_in_date: date | None = date(2027, 3, 1),
    expected_close_date: date | None = date(2027, 2, 1),
    win_probability: int | None = 60,
    lost_reason: str | None = None,
) -> CrmOpportunity:
    """一个虚构商机。金额 1200000 分（虚构值，即 12000 元首年）。"""
    return CrmOpportunity(
        org_id=org_id,
        site_id=site_id,
        company_id=company_id,
        lead_id=lead_id,
        name=name,
        owner_user_id=owner_user_id,
        stage=stage,
        expected_first_year_amount_fen=expected_first_year_amount_fen,
        membership_tier=membership_tier,
        space_type=space_type,
        seats_needed=seats_needed,
        area_sqm=area_sqm,
        expected_move_in_date=expected_move_in_date,
        expected_close_date=expected_close_date,
        win_probability=win_probability,
        lost_reason=lost_reason,
    )


@pytest.fixture()
def db_path(tmp_path):
    """全新临时 SQLite 文件路径（文件本身由 alembic 创建）。"""
    return str(tmp_path / "test-2771.db")


@pytest.fixture()
def upgraded_db(db_path):
    """upgrade head 后的数据库路径。"""
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"alembic upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    yield db_path
    run_alembic("downgrade", "base", db_path=db_path)


@pytest.fixture()
def session(upgraded_db):
    """带外键强制的 SQLAlchemy 会话。"""
    engine = create_engine(f"sqlite:///{upgraded_db}")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    sess = Session(engine)
    yield sess
    sess.close()
    engine.dispose()


@pytest.fixture()
def company(session):
    """SITE_A 下已入库的一家虚构客户公司。"""
    row = make_company()
    session.add(row)
    session.commit()
    return row


@pytest.fixture()
def lead(session):
    """SITE_A 下已入库的一条虚构来源线索。"""
    row = make_lead()
    session.add(row)
    session.commit()
    return row
