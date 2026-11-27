"""AC2：stage=lost 且 lost_reason 为空的记录被 CHECK 拒绝。

平台验收标准逐字：
2. stage=lost 且 lost_reason 为空的记录被 CHECK 拒绝（pytest 通过）

CHECK 约束名 ck_opportunity_lost_reason，见 src/models.py 与
迁移 0002：stage <> 'lost' OR lost_reason IS NOT NULL。
"""

import pytest
from sqlalchemy.exc import IntegrityError

from tests.conftest import make_opportunity


def test_lost_without_reason_rejected(session, company):
    row = make_opportunity(company.id, stage="lost", lost_reason=None)
    session.add(row)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_lost_with_reason_accepted(session, company):
    row = make_opportunity(company.id, stage="lost", lost_reason="price")
    session.add(row)
    session.commit()
    assert row.id is not None
    assert row.stage == "lost"
    assert row.lost_reason == "price"


def test_won_without_reason_accepted(session, company):
    row = make_opportunity(company.id, stage="won", lost_reason=None)
    session.add(row)
    session.commit()
    assert row.id is not None


def test_other_stages_without_reason_accepted(session, company):
    for stage in ("discovery", "site_visit", "proposal", "negotiation"):
        row = make_opportunity(
            company.id, stage=stage, lost_reason=None, name=f"虚构商机-{stage}"
        )
        session.add(row)
        session.commit()
        assert row.id is not None


def test_update_to_lost_without_reason_rejected(session, company):
    row = make_opportunity(company.id, stage="proposal", lost_reason=None)
    session.add(row)
    session.commit()
    row.stage = "lost"
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
