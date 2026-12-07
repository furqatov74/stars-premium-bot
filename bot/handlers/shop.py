from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.database import Database
from bot.filters import NotBanned
from bot.keyboards import (
    BTN_BUY_PREMIUM,
    BTN_BUY_STARS,
    MAIN_MENU_BUTTONS,
    admin_order_action_kb,
    main_menu_kb,
    payment_method_kb,
    premium_plans_kb,
    recipient_username_kb,
    stars_packages_kb,
)
from bot.states import BuyPremiumState, BuyStarsState
from bot.utils import (
    escape_html,
    fmt_money,
    fmt_num,
    format_product_name,
    normalize_username,
    notify_admins,
)

router = Router(name="shop")
router.message.filter(NotBanned())
router.callback_query.filter(NotBanned())


async def _ask_recipient_username(
    target: Message,
    own_username: str | None,
    product_label: str,
    total_price: int,
) -> None:
    text = (
        f"🛒 Tanlangan mahsulot: <b>{product_label}</b>\n"
        f"💵 Narxi: <b>{fmt_money(total_price)}</b>\n\n"
        "👤 Qabul qiluvchi Telegram <b>@username</b> ni kiriting\n"
        "(masalan: <code>@foydalanuvchi</code>):"
    )
    await target.answer(
        text,
        reply_markup=recipient_username_kb(own_username),
        parse_mode="HTML",
    )


async def _show_payment_choice(
    target: Message,
    db: Database,
    user_id: int,
    product_type: str,
    quantity: int,
    target_username: str,
    total_price: int,
) -> None:
    db_user = await db.get_user(user_id)
    balance = db_user["balance"] if db_user else 0
    product_label = format_product_name(product_type, quantity)
    text = (
        "📋 <b>Buyurtmani tasdiqlash</b>\n\n"
        f"📦 Mahsulot: <b>{product_label}</b>\n"
        f"👤 Qabul qiluvchi: <code>{escape_html(target_username)}</code>\n"
        f"💵 To'lov summasi: <b>{fmt_money(total_price)}</b>\n"
        f"💳 Sizning balansingiz: <b>{fmt_money(balance)}</b>\n\n"
        "To'lov usulini tanlang:"
    )
    await target.answer(
        text,
        reply_markup=payment_method_kb(balance, total_price),
        parse_mode="HTML",
    )


async def _notify_admins_new_order(
    bot: Bot,
    config: Config,
    order_id: int,
    buyer_id: int,
    buyer_username: str | None,
    buyer_name: str,
    product_type: str,
    quantity: int,
    target_username: str,
    total_price: int,
    payment_method: str,
    file_id: str | None = None,
    file_type: str | None = None,
) -> None:
    product_label = format_product_name(product_type, quantity)
    pay_text = "💳 Balansdan to'landi" if payment_method == "balance" else "🧾 Karta cheki yuborildi"
    buyer_uname = f"@{escape_html(buyer_username)}" if buyer_username else "yo'q"
    admin_text = (
        f"🆕 <b>Yangi buyurtma #{order_id}</b>\n\n"
        f"📦 Mahsulot: <b>{product_label}</b>\n"
        f"👤 Kimga: <code>{escape_html(target_username)}</code>\n"
        f"💵 Summa: <b>{fmt_money(total_price)}</b>\n"
        f"💳 To'lov: {pay_text}\n\n"
        f"🛒 Xaridor: {escape_html(buyer_name)} ({buyer_uname})\n"
        f"🆔 Xaridor ID: <code>{buyer_id}</code>"
    )
    await notify_admins(
        bot=bot,
        config=config,
        text=admin_text,
        reply_markup=admin_order_action_kb(order_id),
        file_id=file_id,
        file_type=file_type,
    )


# ==================== STARS FLOW ====================


@router.message(F.text == BTN_BUY_STARS)
async def start_buy_stars(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    if message.from_user:
        await db.ensure_user(
            message.from_user.id, message.from_user.username, message.from_user.full_name
        )
    prices = await db.get_prices()
    await state.set_state(BuyStarsState.choosing_amount)
    await message.answer(
        f"⭐ <b>Telegram Stars sotib olish</b>\n\n"
        f"💰 1 Star narxi: <b>{fmt_money(prices['star_price'])}</b>\n"
        f"📌 Minimal miqdor: <b>{fmt_num(prices['min_stars'])} ta</b>\n\n"
        "Paketni tanlang yoki o'zingiz xohlagan miqdorni kiriting:",
        reply_markup=stars_packages_kb(prices["star_price"]),
        parse_mode="HTML",
    )


@router.callback_query(BuyStarsState.choosing_amount, F.data.startswith("stars_qty:"))
async def cb_stars_preset(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    amount = int(callback.data.split(":", 1)[1])
    prices = await db.get_prices()
    total_price = amount * prices["star_price"]

    await state.update_data(product_type="stars", quantity=amount, total_price=total_price)
    await state.set_state(BuyStarsState.entering_username)
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await _ask_recipient_username(
            callback.message,
            callback.from_user.username if callback.from_user else None,
            format_product_name("stars", amount),
            total_price,
        )
    await callback.answer()


@router.callback_query(BuyStarsState.choosing_amount, F.data == "stars_custom")
async def cb_stars_custom(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    prices = await db.get_prices()
    await state.set_state(BuyStarsState.entering_custom_amount)
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(
            f"✏️ Nechta Stars sotib olmoqchisiz?\n"
            f"({fmt_num(prices['min_stars'])} dan {fmt_num(prices['max_stars'])} gacha butun son kiriting):",
            parse_mode="HTML",
        )
    await callback.answer()


@router.message(BuyStarsState.entering_custom_amount, ~F.text.in_(MAIN_MENU_BUTTONS))
async def msg_stars_custom_amount(message: Message, state: FSMContext, db: Database) -> None:
    raw = (message.text or "").strip().replace(" ", "")
    if not raw.isdigit():
        await message.answer("⚠️ Iltimos, faqat musbat butun son kiriting (masalan: 350).")
        return

    amount = int(raw)
    prices = await db.get_prices()
    if amount < prices["min_stars"] or amount > prices["max_stars"]:
        await message.answer(
            f"⚠️ Miqdor {fmt_num(prices['min_stars'])} dan {fmt_num(prices['max_stars'])} gacha bo'lishi kerak."
        )
        return

    total_price = amount * prices["star_price"]
    await state.update_data(product_type="stars", quantity=amount, total_price=total_price)
    await state.set_state(BuyStarsState.entering_username)
    await _ask_recipient_username(
        message,
        message.from_user.username if message.from_user else None,
        format_product_name("stars", amount),
        total_price,
    )


# ==================== PREMIUM FLOW ====================


@router.message(F.text == BTN_BUY_PREMIUM)
async def start_buy_premium(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    if message.from_user:
        await db.ensure_user(
            message.from_user.id, message.from_user.username, message.from_user.full_name
        )
    prices = await db.get_prices()
    await state.set_state(BuyPremiumState.choosing_plan)
    await message.answer(
        "💎 <b>Telegram Premium sotib olish</b>\n\n"
        "Telegram Premium obunasi hadya (Gift) ko'rinishida yuboriladi.\n"
        "Kerakli muddatni tanlang:",
        reply_markup=premium_plans_kb(prices),
        parse_mode="HTML",
    )


@router.callback_query(BuyPremiumState.choosing_plan, F.data.startswith("prem_plan:"))
async def cb_premium_plan(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    months = int(callback.data.split(":", 1)[1])
    if months not in (3, 6, 12):
        await callback.answer("Noto'g'ri tarif.", show_alert=True)
        return

    prices = await db.get_prices()
    total_price = prices[f"premium_{months}"]
    await state.update_data(product_type="premium", quantity=months, total_price=total_price)
    await state.set_state(BuyPremiumState.entering_username)
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await _ask_recipient_username(
            callback.message,
            callback.from_user.username if callback.from_user else None,
            format_product_name("premium", months),
            total_price,
        )
    await callback.answer()


# ==================== SHARED USERNAME & PAYMENT FLOW ====================


@router.callback_query(BuyStarsState.entering_username, F.data == "use_own_username")
@router.callback_query(BuyPremiumState.entering_username, F.data == "use_own_username")
async def cb_use_own_username(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    user = callback.from_user
    if not user or not user.username:
        await callback.answer("Sizda Telegram @username o'rnatilmagan!", show_alert=True)
        return

    target_username = f"@{user.username}"
    await state.update_data(target_username=target_username)
    data = await state.get_data()

    current_state = await state.get_state()
    if current_state == BuyStarsState.entering_username.state:
        await state.set_state(BuyStarsState.choosing_payment)
    else:
        await state.set_state(BuyPremiumState.choosing_payment)

    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await _show_payment_choice(
            callback.message,
            db,
            user.id,
            data["product_type"],
            data["quantity"],
            target_username,
            data["total_price"],
        )
    await callback.answer()


@router.message(BuyStarsState.entering_username, ~F.text.in_(MAIN_MENU_BUTTONS))
@router.message(BuyPremiumState.entering_username, ~F.text.in_(MAIN_MENU_BUTTONS))
async def msg_enter_username(message: Message, state: FSMContext, db: Database) -> None:
    if not message.from_user:
        return
    normalized = normalize_username(message.text or "")
    if not normalized:
        await message.answer(
            "⚠️ Noto'g'ri @username formati!\n"
            "Username 5–32 ta belgi (harf, raqam va _) dan iborat bo'lishi kerak. Qaytadan kiriting:"
        )
        return

    await state.update_data(target_username=normalized)
    data = await state.get_data()

    current_state = await state.get_state()
    if current_state == BuyStarsState.entering_username.state:
        await state.set_state(BuyStarsState.choosing_payment)
    else:
        await state.set_state(BuyPremiumState.choosing_payment)

    await _show_payment_choice(
        message,
        db,
        message.from_user.id,
        data["product_type"],
        data["quantity"],
        normalized,
        data["total_price"],
    )


@router.callback_query(BuyStarsState.choosing_payment, F.data == "pay_method:balance")
@router.callback_query(BuyPremiumState.choosing_payment, F.data == "pay_method:balance")
async def cb_pay_from_balance(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    bot: Bot,
    config: Config,
) -> None:
    user = callback.from_user
    if not user:
        return
    data = await state.get_data()

    order_id, err = await db.create_order_from_balance(
        user_id=user.id,
        product_type=data["product_type"],
        quantity=data["quantity"],
        target_username=data["target_username"],
        total_price=data["total_price"],
    )
    if err == "insufficient_balance" or order_id is None:
        await callback.answer("❌ Balansingizda mablag' yetarli emas!", show_alert=True)
        return

    await state.clear()
    product_label = format_product_name(data["product_type"], data["quantity"])
    if callback.message:
        await callback.message.edit_text(
            f"✅ <b>Buyurtma #{order_id} qabul qilindi!</b>\n\n"
            f"📦 Mahsulot: <b>{product_label}</b>\n"
            f"👤 Kimga: <code>{escape_html(data['target_username'])}</code>\n"
            f"💵 To'landi: <b>{fmt_money(data['total_price'])}</b>\n\n"
            "⏳ Admin tez orada buyurtmani bajaradi.",
            parse_mode="HTML",
        )
        await callback.message.answer("🏠 Asosiy menyu:", reply_markup=main_menu_kb())

    await _notify_admins_new_order(
        bot=bot,
        config=config,
        order_id=order_id,
        buyer_id=user.id,
        buyer_username=user.username,
        buyer_name=user.full_name,
        product_type=data["product_type"],
        quantity=data["quantity"],
        target_username=data["target_username"],
        total_price=data["total_price"],
        payment_method="balance",
    )
    await callback.answer()


@router.callback_query(BuyStarsState.choosing_payment, F.data == "pay_method:direct_card")
@router.callback_query(BuyPremiumState.choosing_payment, F.data == "pay_method:direct_card")
async def cb_pay_direct_card(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    data = await state.get_data()
    settings = await db.get_all_settings()
    current_state = await state.get_state()
    if current_state == BuyStarsState.choosing_payment.state:
        await state.set_state(BuyStarsState.waiting_direct_receipt)
    else:
        await state.set_state(BuyPremiumState.waiting_direct_receipt)

    text = (
        "💳 <b>Karta orqali to'lov</b>\n\n"
        f"💰 To'lov summasi: <b>{fmt_money(data['total_price'])}</b>\n"
        f"💳 Karta raqami: <code>{escape_html(settings['card_number'])}</code>\n"
        f"👤 Karta egasi: <b>{escape_html(settings['card_holder'])}</b>\n\n"
        "📸 To'lovni amalga oshirib, <b>chek (skrinshot yoki PDF)</b> ni shu yerga yuboring:"
    )
    if callback.message:
        await callback.message.edit_text(text, parse_mode="HTML")
    await callback.answer()


@router.message(BuyStarsState.waiting_direct_receipt, F.photo | F.document)
@router.message(BuyPremiumState.waiting_direct_receipt, F.photo | F.document)
async def msg_direct_receipt(
    message: Message,
    state: FSMContext,
    db: Database,
    bot: Bot,
    config: Config,
) -> None:
    user = message.from_user
    if not user:
        return

    if message.photo:
        file_id = message.photo[-1].file_id
        file_type = "photo"
    elif message.document:
        file_id = message.document.file_id
        file_type = "document"
    else:
        return

    data = await state.get_data()
    order_id = await db.create_direct_order(
        user_id=user.id,
        product_type=data["product_type"],
        quantity=data["quantity"],
        target_username=data["target_username"],
        total_price=data["total_price"],
        receipt_file_id=file_id,
        receipt_type=file_type,
    )
    await state.clear()

    product_label = format_product_name(data["product_type"], data["quantity"])
    await message.answer(
        f"✅ <b>Buyurtma #{order_id} va chek yuborildi!</b>\n\n"
        f"📦 Mahsulot: <b>{product_label}</b>\n"
        f"👤 Kimga: <code>{escape_html(data['target_username'])}</code>\n"
        f"💵 Summa: <b>{fmt_money(data['total_price'])}</b>\n\n"
        "⏳ Admin to'lovni tekshirib, buyurtmani bajaradi.",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )

    await _notify_admins_new_order(
        bot=bot,
        config=config,
        order_id=order_id,
        buyer_id=user.id,
        buyer_username=user.username,
        buyer_name=user.full_name,
        product_type=data["product_type"],
        quantity=data["quantity"],
        target_username=data["target_username"],
        total_price=data["total_price"],
        payment_method="direct_card",
        file_id=file_id,
        file_type=file_type,
    )


@router.message(BuyStarsState.waiting_direct_receipt)
@router.message(BuyPremiumState.waiting_direct_receipt)
async def msg_invalid_direct_receipt(message: Message) -> None:
    await message.answer(
        "⚠️ Iltimos, to'lov chekini <b>rasm (skrinshot)</b> yoki <b>fayl (PDF)</b> ko'rinishida yuboring.\n"
        "Bekor qilish uchun /cancel bosing.",
        parse_mode="HTML",
    )
