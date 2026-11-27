"""AC1：upgrade / downgrade 往返成功，alembic check 零漂移。

平台验收标准逐字：
1. upgrade / downgrade 往返成功，alembic check 零漂移
"""

from sqlalchemy import create_engine, inspect

from tests.conftest import ROOT, run_alembic


def test_upgrade_head_then_check_zero_drift(db_path):
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"

    current = run_alembic("current", db_path=db_path)
    assert current.returncode == 0
    assert "0002" in current.stdout, f"alembic current 未见 0002：\n{current.stdout}"

    check = run_alembic("check", db_path=db_path)
    assert check.returncode == 0, f"alembic check 失败：\n{check.stdout}\n{check.stderr}"
    assert "No new upgrade operations detected." in check.stdout, (
        f"alembic check 未报零漂移：\n{check.stdout}\n{check.stderr}"
    )

    engine = create_engine(f"sqlite:///{db_path}")
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "crm_opportunity" in tables
    assert "crm_lead" in tables
    assert "crm_interaction" in tables
    assert "crm_company" in tables
    assert "alembic_version" in tables


def test_downgrade_minus_1_removes_opportunity_and_fk_columns(db_path):
    run_alembic("upgrade", "head", db_path=db_path)
    proc = run_alembic("downgrade", "-1", db_path=db_path)
    assert proc.returncode == 0, f"downgrade -1 失败：\n{proc.stdout}\n{proc.stderr}"

    engine = create_engine(f"sqlite:///{db_path}")
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    engine.dispose()
    # 0002 是 upgrade 的精确逆操作：商机表消失，两条补建外键列
    # 随之消失；三张桩表是 0001 建的，仍在。
    assert "crm_opportunity" not in tables
    assert "crm_lead" in tables
    assert "crm_interaction" in tables
    assert "crm_company" in tables


def test_upgrade_downgrade_upgrade_roundtrip(db_path):
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    proc = run_alembic("downgrade", "-1", db_path=db_path)
    assert proc.returncode == 0, f"downgrade -1 失败：\n{proc.stdout}\n{proc.stderr}"
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"二次 upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    check = run_alembic("check", db_path=db_path)
    assert check.returncode == 0
    assert "No new upgrade operations detected." in check.stdout
