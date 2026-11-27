"""AC3：预计首年金额列类型为 bigint，写入负数被拒绝。

平台验收标准逐字：
3. expected_first_year_amount_fen 列类型为 bigint，写入负数被拒绝（pytest 通过）

列类型一半由 SQLAlchemy 模型断言（BigInteger）加 SQLite 实测
列类型名核对；负数一半由 CHECK 约束 ck_opportunity_amount_nonneg
拒绝。另有一项大值往返：3,000,000,000 分（虚构值，3000 万元首年）
超过 int32 上限，证明列不是 32 位整数。
"""

import pytest
from sqlalchemy import BigInteger, create_engine, inspect
from sqlalchemy.exc import IntegrityError

from tests.conftest import make_opportunity


def test_amount_column_type_is_bigint(upgraded_db):
    engine = create_engine(f"sqlite:///{upgraded_db}")
    insp = inspect(engine)
    columns = {c["name"]: c for c in insp.get_columns("crm_opportunity")}
    engine.dispose()
    assert "expected_first_year_amount_fen" in columns
    col_type = columns["expected_first_year_amount_fen"]["type"]
    assert isinstance(col_type, BigInteger), f"列类型不是 BigInteger：{col_type!r}"
    # SQLite 实测类型名：BigInteger 渲染为 BIGINT。
    assert str(col_type).upper() == "BIGINT", f"实测类型名不是 BIGINT：{col_type}"


def test_negative_amount_rejected(session, company):
    row = make_opportunity(company.id, expected_first_year_amount_fen=-1)
    session.add(row)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_large_negative_amount_rejected(session, company):
    row = make_opportunity(company.id, expected_first_year_amount_fen=-3000000000)
    session.add(row)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_zero_amount_accepted(session, company):
    row = make_opportunity(company.id, expected_first_year_amount_fen=0)
    session.add(row)
    session.commit()
    assert row.expected_first_year_amount_fen == 0


def test_large_amount_over_int32_roundtrips(session, company):
    # 3,000,000,000 分 > 2,147,483,647（int32 上限），虚构值。
    row = make_opportunity(company.id, expected_first_year_amount_fen=3000000000)
    session.add(row)
    session.commit()
    assert row.expected_first_year_amount_fen == 3000000000
