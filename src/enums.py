"""枚举值（#2771 最小样品）。

任务编码：S2-CRM-006。membership_tier 的四个取值复用
``crm/enums.py`` 的 flex / standard / premium / strategic；本样品
没有真实的 ``crm`` 包，所以把同一组取值放在这里当接口桩，
落库时把 ``src/enums.py`` 换成真实的 ``crm/enums.py`` 即可，
取值本身不变。其他三组枚举（stage / space_type / lost_reason）
的取值逐字来自任务描述。
"""

from __future__ import annotations

#: 商机阶段（默认 discovery）。
STAGES = (
    "discovery",
    "site_visit",
    "proposal",
    "negotiation",
    "won",
    "lost",
)

#: 阶段中文说明（任务描述逐字）。
STAGE_LABELS = {
    "discovery": "初步接洽",
    "site_visit": "实地带看",
    "proposal": "方案报价",
    "negotiation": "商务谈判",
    "won": "赢单",
    "lost": "输单",
}

#: 意向会籍档位（复用 crm/enums.py，见模块 docstring）。
MEMBERSHIP_TIERS = ("flex", "standard", "premium", "strategic")

#: 空间需求类型。
SPACE_TYPES = ("hot_desk", "fixed_desk", "private_office", "suite")

#: 空间需求类型中文说明（任务描述逐字）。
SPACE_TYPE_LABELS = {
    "hot_desk": "流动工位",
    "fixed_desk": "固定工位",
    "private_office": "独立办公室",
    "suite": "套间或整层",
}

#: 输单原因。
LOST_REASONS = ("price", "location", "space", "competitor", "timing", "other")

#: 输单原因中文说明（任务描述逐字）。
LOST_REASON_LABELS = {
    "price": "价格",
    "location": "位置",
    "space": "空间不符",
    "competitor": "选择竞品",
    "timing": "时间不合适",
    "other": "其他",
}
