"""AC4：两条补建外键在 upgrade 后存在、downgrade 后移除。

平台验收标准逐字：
4. 两条补建外键在 upgrade 后存在、downgrade 后移除（pytest 通过）

两条外键：
- crm_interaction.opportunity_id -> crm_opportunity.id
- crm_lead.converted_opportunity_id -> crm_opportunity.id

存在性用 SQLAlchemy inspector.get_foreign_keys 核对（约束名、
约束列、指向表三项全对）；移除用 downgrade -1 后列消失核对
（列随外键一起由 0002 加、由 0002 的 downgrade 删）。
另有一项写入核对：外键指向不存在的商机时插入被拒。
"""

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError

from tests.conftest import (
    make_lead,
    make_opportunity,
    run_alembic,
)
from src.models import CrmInteraction


def _foreign_keys(db_path, table):
    engine = create_engine(f"sqlite:///{db_path}")
    fks = inspect(engine).get_foreign_keys(table)
    engine.dispose()
    return fks


def test_fk_columns_exist_after_upgrade(upgraded_db):
    interaction_fks = _foreign_keys(upgraded_db, "crm_interaction")
    assert any(
        fk["constrained_columns"] == ["opportunity_id"]
        and fk["referred_table"] == "crm_opportunity"
        and fk["referred_columns"] == ["id"]
        for fk in interaction_fks
    ), f"crm_interaction 的 opportunity_id 外键不存在：{interaction_fks}"

    lead_fks = _foreign_keys(upgraded_db, "crm_lead")
    assert any(
        fk["constrained_columns"] == ["converted_opportunity_id"]
        and fk["referred_table"] == "crm_opportunity"
        and fk["referred_columns"] == ["id"]
        for fk in lead_fks
    ), f"crm_lead 的 converted_opportunity_id 外键不存在：{lead_fks}"


def test_fk_names_match_migration(upgraded_db):
    interaction_fks = _foreign_keys(upgraded_db, "crm_interaction")
    assert any(
        fk["name"] == "fk_crm_interaction_opportunity_id_crm_opportunity"
        for fk in interaction_fks
    ), f"外键名不符：{interaction_fks}"
    lead_fks = _foreign_keys(upgraded_db, "crm_lead")
    assert any(
        fk["name"] == "fk_crm_lead_converted_opportunity_id_crm_opportunity"
        for fk in lead_fks
    ), f"外键名不符：{lead_fks}"


def test_fk_columns_removed_after_downgrade(db_path):
    run_alembic("upgrade", "head", db_path=db_path)
    proc = run_alembic("downgrade", "-1", db_path=db_path)
    assert proc.returncode == 0, f"downgrade -1 失败：\n{proc.stdout}\n{proc.stderr}"

    engine = create_engine(f"sqlite:///{db_path}")
    insp = inspect(engine)
    interaction_cols = {c["name"] for c in insp.get_columns("crm_interaction")}
    lead_cols = {c["name"] for c in insp.get_columns("crm_lead")}
    interaction_fks = insp.get_foreign_keys("crm_interaction")
    lead_fks = insp.get_foreign_keys("crm_lead")
    engine.dispose()
    assert "opportunity_id" not in interaction_cols
    assert "converted_opportunity_id" not in lead_cols
    assert interaction_fks == []
    assert lead_fks == []


def test_fk_columns_return_after_reupgrade(db_path):
    run_alembic("upgrade", "head", db_path=db_path)
    run_alembic("downgrade", "-1", db_path=db_path)
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"二次 upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    interaction_fks = _foreign_keys(db_path, "crm_interaction")
    lead_fks = _foreign_keys(db_path, "crm_lead")
    assert any(
        fk["constrained_columns"] == ["opportunity_id"]
        and fk["referred_table"] == "crm_opportunity"
        for fk in interaction_fks
    )
    assert any(
        fk["constrained_columns"] == ["converted_opportunity_id"]
        and fk["referred_table"] == "crm_opportunity"
        for fk in lead_fks
    )


def test_fk_rejects_unknown_opportunity(session, company):
    import uuid

    row = CrmInteraction(
        org_id=company.org_id,
        site_id=company.site_id,
        summary="虚构互动记录",
        opportunity_id=uuid.UUID("99999999-9999-4999-8999-999999999999"),
    )
    session.add(row)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_lead_converted_opportunity_link_roundtrips(session, company, lead):
    row = make_opportunity(company.id, lead_id=lead.id)
    session.add(row)
    session.commit()
    lead.converted_opportunity_id = row.id
    session.commit()
    assert lead.converted_opportunity_id == row.id
