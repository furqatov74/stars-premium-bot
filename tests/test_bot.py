from __future__ import annotations

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import Config
from bot.database import Database
from bot.handlers import setup_routers
from bot.keyboards import (
    admin_card_kb,
    admin_main_kb,
    admin_order_action_kb,
    admin_prices_kb,
    admin_topup_action_kb,
    main_menu_kb,
    payment_method_kb,
    premium_plans_kb,
    stars_packages_kb,
    topup_amounts_kb,
)
from bot.utils import fmt_money, format_product_name, normalize_username


@pytest_asyncio.fixture
async def db(tmp_path):
    cfg = Config(bot_token="123:test", admin_ids=(1,), db_path=tmp_path / "test.db")
    database = Database(db_path=cfg.db_path, default_settings=cfg.default_settings_map())
    await database.init()
    yield database
    await database.close()


def test_config_from_env(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "BOT_TOKEN=999:ABC\nADMIN_IDS=101, 202, 101\nDEFAULT_STAR_PRICE=275\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.delenv("ADMIN_IDS", raising=False)
    cfg = Config.from_env(env_file)
    assert cfg.bot_token == "999:ABC"
    assert cfg.admin_ids == (101, 202)
    assert cfg.default_star_price == 275


def test_utils_helpers():
    assert normalize_username("ali_user1") == "@ali_user1"
    assert normalize_username(" @Vali_99 ") == "@Vali_99"
    assert normalize_username("ab") is None
    assert normalize_username("bad user!") is None
    assert fmt_money(180000) == "180 000 so'm"
    assert "Stars" in format_product_name("stars", 100)
    assert "3 oy" in format_product_name("premium", 3)


def test_no_web_app_in_any_keyboard():
    cfg = Config(bot_token="123:test")
    settings = cfg.default_settings_map()
    prices = {
        "premium_3": 180_000,
        "premium_6": 260_000,
        "premium_12": 460_000,
    }
    inline_kbs = [
        stars_packages_kb(260),
        premium_plans_kb(prices),
        payment_method_kb(50_000, 100_000),
        topup_amounts_kb(),
        admin_main_kb(),
        admin_prices_kb(settings),
        admin_card_kb(settings),
        admin_topup_action_kb(1),
        admin_order_action_kb(1),
    ]
    for kb in inline_kbs:
        for row in kb.inline_keyboard:
            for btn in row:
                assert btn.web_app is None

    reply_kb = main_menu_kb()
    for row in reply_kb.keyboard:
        for btn in row:
            assert btn.web_app is None


@pytest.mark.asyncio
async def test_user_and_referral_topup_flow(db: Database):
    ref_user, is_new_ref = await db.ensure_user(100, "referrer", "Referrer")
    assert is_new_ref is True
    assert ref_user["balance"] == 0

    # Yangi foydalanuvchi referal bilan
    buyer, is_new_buyer = await db.ensure_user(200, "buyer", "Buyer", referred_by=100)
    assert is_new_buyer is True
    assert buyer["referred_by"] == 100

    # O'z-o'ziga referal berilmasligi kerak
    solo, _ = await db.ensure_user(300, "solo", "Solo", referred_by=300)
    assert solo["referred_by"] is None

    # 1-chek tasdiqlanganda balans + referal bonus beriladi
    topup_id = await db.create_topup(200, 50_000, "file_1", "photo")
    res = await db.approve_topup(topup_id, admin_id=1)
    assert res is not None
    assert res["new_balance"] == 50_000
    assert res["referral_awarded_to"] == 100
    assert res["referral_bonus"] == 1000

    # Qayta tasdiqlashga urinish rad etiladi
    assert await db.approve_topup(topup_id, admin_id=1) is None

    # 2-chekda referal bonus ikkinchi marta berilmasligi kerak
    topup2_id = await db.create_topup(200, 20_000, "file_2", "photo")
    res2 = await db.approve_topup(topup2_id, admin_id=1)
    assert res2 is not None
    assert res2["new_balance"] == 70_000
    assert res2["referral_awarded_to"] is None

    ref_updated = await db.get_user(100)
    assert ref_updated["balance"] == 1000
    assert ref_updated["referral_earnings"] == 1000


@pytest.mark.asyncio
async def test_orders_balance_and_refund_and_direct_card(db: Database):
    await db.ensure_user(10, "u10", "User Ten")
    await db.adjust_balance(10, 30_000)

    # Balans yetarli bo'lmagan holat
    oid_fail, err = await db.create_order_from_balance(10, "stars", 500, "@u10", 130_000)
    assert oid_fail is None
    assert err == "insufficient_balance"

    # Balansdan xarid va bekor qilib pulni qaytarish
    oid, err = await db.create_order_from_balance(10, "stars", 100, "@u10", 26_000)
    assert err is None and oid is not None
    u = await db.get_user(10)
    assert u["balance"] == 4_000

    cancelled = await db.cancel_order(oid, admin_id=1)
    assert cancelled is not None
    assert cancelled["refunded_amount"] == 26_000
    u = await db.get_user(10)
    assert u["balance"] == 30_000
    assert await db.complete_order(oid, admin_id=1) is None

    # To'g'ridan-to'g'ri karta cheki bilan Premium xarid va bajarish
    direct_id = await db.create_direct_order(
        user_id=10,
        product_type="premium",
        quantity=3,
        target_username="@friend",
        total_price=180_000,
        receipt_file_id="doc_1",
        receipt_type="document",
    )
    completed = await db.complete_order(direct_id, admin_id=1)
    assert completed is not None
    assert completed["status"] == "completed"

    stats = await db.get_stats()
    assert stats["total_users"] == 1
    assert stats["completed_orders"] == 1
    assert stats["total_revenue"] == 180_000


@pytest.mark.asyncio
async def test_settings_and_router_wiring(db: Database):
    await db.set_setting("star_price", "300")
    await db.set_setting("premium_3", "195000")
    prices = await db.get_prices()
    assert prices["star_price"] == 300
    assert prices["premium_3"] == 195000

    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_routers())
    assert len(dp.sub_routers) == 1
