from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from bot.utils import STAR_PRESETS, TOPUP_PRESETS, fmt_money, fmt_num

BTN_BUY_STARS = "⭐ Stars sotib olish"
BTN_BUY_PREMIUM = "💎 Premium sotib olish"
BTN_PROFILE = "👤 Mening hisobim"
BTN_TOPUP = "💰 Balans to'ldirish"
BTN_PRICES = "📊 Narxlar"
BTN_REFERRAL = "🎁 Referal tizimi"
BTN_SUPPORT = "☎️ Yordam"
BTN_CANCEL = "❌ Bekor qilish"

MAIN_MENU_BUTTONS = (
    BTN_BUY_STARS,
    BTN_BUY_PREMIUM,
    BTN_PROFILE,
    BTN_TOPUP,
    BTN_PRICES,
    BTN_REFERRAL,
    BTN_SUPPORT,
    BTN_CANCEL,
)


def main_menu_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=BTN_BUY_STARS), KeyboardButton(text=BTN_BUY_PREMIUM))
    builder.row(KeyboardButton(text=BTN_TOPUP), KeyboardButton(text=BTN_PROFILE))
    builder.row(KeyboardButton(text=BTN_PRICES), KeyboardButton(text=BTN_REFERRAL))
    builder.row(KeyboardButton(text=BTN_SUPPORT))
    return builder.as_markup(resize_keyboard=True)


def cancel_reply_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_CANCEL)]],
        resize_keyboard=True,
    )


def stars_packages_kb(star_price: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for amount in STAR_PRESETS:
        price = amount * star_price
        builder.button(
            text=f"⭐ {fmt_num(amount)} — {fmt_money(price)}",
            callback_data=f"stars_qty:{amount}",
        )
    builder.adjust(2)
    builder.row(
        InlineKeyboardButton(text="✏️ Boshqa miqdor kiritish", callback_data="stars_custom")
    )
    builder.row(InlineKeyboardButton(text="⬅️ Ortga", callback_data="close_menu"))
    return builder.as_markup()


def premium_plans_kb(prices: dict[str, int]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"💎 3 oylik Premium — {fmt_money(prices['premium_3'])}",
        callback_data="prem_plan:3",
    )
    builder.button(
        text=f"💎 6 oylik Premium — {fmt_money(prices['premium_6'])}",
        callback_data="prem_plan:6",
    )
    builder.button(
        text=f"💎 12 oylik Premium — {fmt_money(prices['premium_12'])}",
        callback_data="prem_plan:12",
    )
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="⬅️ Ortga", callback_data="close_menu"))
    return builder.as_markup()


def recipient_username_kb(own_username: str | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if own_username:
        builder.row(
            InlineKeyboardButton(
                text=f"🙋‍♂️ O'zimga (@{own_username})",
                callback_data="use_own_username",
            )
        )
    builder.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="flow_cancel"))
    return builder.as_markup()


def payment_method_kb(balance: int, total_price: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if balance >= total_price:
        builder.row(
            InlineKeyboardButton(
                text=f"💳 Balansdan to'lash ({fmt_money(balance)})",
                callback_data="pay_method:balance",
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="🧾 Karta orqali to'lash (Chek yuborish)",
            callback_data="pay_method:direct_card",
        )
    )
    if balance < total_price:
        builder.row(
            InlineKeyboardButton(
                text="💰 Balansni to'ldirish",
                callback_data="go_topup",
            )
        )
    builder.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="flow_cancel"))
    return builder.as_markup()


def topup_amounts_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for amount in TOPUP_PRESETS:
        builder.button(text=fmt_money(amount), callback_data=f"topup_amt:{amount}")
    builder.adjust(2)
    builder.row(
        InlineKeyboardButton(text="✏️ Boshqa summa kiritish", callback_data="topup_custom")
    )
    builder.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="flow_cancel"))
    return builder.as_markup()


def profile_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="💰 Balans to'ldirish", callback_data="go_topup"),
        InlineKeyboardButton(text="📦 Buyurtmalarim", callback_data="my_orders"),
    )
    return builder.as_markup()


def admin_main_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Statistika", callback_data="adm:stats")
    builder.button(text="📦 Kutilayotgan buyurtmalar", callback_data="adm:orders")
    builder.button(text="🧾 Kutilayotgan cheklar", callback_data="adm:topups")
    builder.button(text="💲 Narxlarni tahrirlash", callback_data="adm:prices")
    builder.button(text="💳 Karta va Yordam", callback_data="adm:card")
    builder.button(text="👤 Foydalanuvchi balansi", callback_data="adm:user")
    builder.button(text="📢 Xabar yuborish (Broadcast)", callback_data="adm:broadcast")
    builder.adjust(2)
    return builder.as_markup()


def admin_prices_kb(settings: dict[str, str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"⭐ 1 Star narxi: {settings['star_price']} so'm",
        callback_data="adm_set:star_price",
    )
    builder.button(
        text=f"⭐ Min Stars: {settings['min_stars']}",
        callback_data="adm_set:min_stars",
    )
    builder.button(
        text=f"💎 Premium 3 oy: {fmt_money(int(settings['premium_3']))}",
        callback_data="adm_set:premium_3",
    )
    builder.button(
        text=f"💎 Premium 6 oy: {fmt_money(int(settings['premium_6']))}",
        callback_data="adm_set:premium_6",
    )
    builder.button(
        text=f"💎 Premium 12 oy: {fmt_money(int(settings['premium_12']))}",
        callback_data="adm_set:premium_12",
    )
    builder.button(
        text=f"🎁 Referal bonus: {fmt_money(int(settings['referral_bonus']))}",
        callback_data="adm_set:referral_bonus",
    )
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="⬅️ Admin menyu", callback_data="adm:home"))
    return builder.as_markup()


def admin_card_kb(settings: dict[str, str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"💳 Karta raqami: {settings['card_number']}",
        callback_data="adm_set:card_number",
    )
    builder.button(
        text=f"👤 Karta egasi: {settings['card_holder']}",
        callback_data="adm_set:card_holder",
    )
    builder.button(
        text=f"☎️ Yordam: {settings['support_username']}",
        callback_data="adm_set:support_username",
    )
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="⬅️ Admin menyu", callback_data="adm:home"))
    return builder.as_markup()


def admin_topup_action_kb(topup_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Tasdiqlash", callback_data=f"adm_topup:approve:{topup_id}")
    builder.button(text="❌ Rad etish", callback_data=f"adm_topup:reject:{topup_id}")
    builder.adjust(2)
    return builder.as_markup()


def admin_order_action_kb(order_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Bajarildi", callback_data=f"adm_order:complete:{order_id}")
    builder.button(text="❌ Bekor qilish", callback_data=f"adm_order:cancel:{order_id}")
    builder.adjust(2)
    return builder.as_markup()


def admin_user_actions_kb(user_id: int, is_banned: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="💰 Balans qo'shish/ayirish", callback_data=f"adm_u_bal:{user_id}")
    ban_text = "🔓 Blokdan ochish" if is_banned else "⛔ Bloklash"
    builder.button(text=ban_text, callback_data=f"adm_u_ban:{user_id}:{0 if is_banned else 1}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="⬅️ Admin menyu", callback_data="adm:home"))
    return builder.as_markup()
