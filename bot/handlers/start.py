from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database import Database
from bot.filters import NotBanned
from bot.keyboards import (
    BTN_CANCEL,
    BTN_PRICES,
    BTN_PROFILE,
    BTN_REFERRAL,
    BTN_SUPPORT,
    main_menu_kb,
    profile_kb,
)
from bot.utils import escape_html, fmt_money, fmt_num, format_product_name, format_status

router = Router(name="start")
router.message.filter(NotBanned())
router.callback_query.filter(NotBanned())


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    db: Database,
) -> None:
    await state.clear()
    user = message.from_user
    if not user:
        return

    referred_by: int | None = None
    if command.args and command.args.strip().isdigit():
        referred_by = int(command.args.strip())

    db_user, is_new = await db.ensure_user(
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
        referred_by=referred_by,
    )

    greeting = (
        f"👋 Assalomu alaykum, <b>{escape_html(user.full_name)}</b>!\n\n"
        "⭐ <b>Telegram Stars</b> va 💎 <b>Telegram Premium</b> sotuvchi rasmiy botga xush kelibsiz.\n\n"
        "🔹 Tezkor yetkazib berish\n"
        "🔹 Qulay narxlar (balans yoki karta orqali to'lov)\n"
        "🔹 O'zingizga yoki do'stingizga sovg'a qilish imkoniyati\n\n"
        f"💳 Sizning balansingiz: <b>{fmt_money(db_user['balance'])}</b>\n"
        "Kerakli bo'limni tanlang:"
    )
    if is_new and db_user.get("referred_by"):
        greeting += "\n\n🎁 Siz referal havola orqali qo'shildingiz!"

    await message.answer(greeting, reply_markup=main_menu_kb(), parse_mode="HTML")


@router.message(Command("cancel"))
@router.message(F.text == BTN_CANCEL)
async def cancel_action(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("🏠 Asosiy menyuga qaytdingiz.", reply_markup=main_menu_kb())


@router.callback_query(F.data == "flow_cancel")
async def cb_flow_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.message:
        await callback.message.edit_text("❌ Jarayon bekor qilindi.")
        await callback.message.answer("🏠 Asosiy menyu:", reply_markup=main_menu_kb())
    await callback.answer()


@router.callback_query(F.data == "close_menu")
async def cb_close_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.message:
        try:
            await callback.message.delete()
        except Exception:
            await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer()


@router.message(F.text == BTN_PROFILE)
async def show_profile(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    user = message.from_user
    if not user:
        return
    db_user, _ = await db.ensure_user(user.id, user.username, user.full_name)
    ref_count = await db.get_referral_count(user.id)
    uname = f"@{escape_html(user.username)}" if user.username else "yo'q"
    text = (
        "👤 <b>Mening hisobim</b>\n\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"👤 Username: {uname}\n"
        f"💰 Balans: <b>{fmt_money(db_user['balance'])}</b>\n"
        f"👥 Taklif qilgan do'stlar: <b>{ref_count}</b> ta\n"
        f"🎁 Referal daromad: <b>{fmt_money(db_user['referral_earnings'])}</b>"
    )
    await message.answer(text, reply_markup=profile_kb(), parse_mode="HTML")


@router.callback_query(F.data == "my_orders")
async def cb_my_orders(callback: CallbackQuery, db: Database) -> None:
    if not callback.from_user:
        return
    orders = await db.list_user_orders(callback.from_user.id, limit=10)
    if not orders:
        await callback.answer("Sizda hali buyurtmalar mavjud emas.", show_alert=True)
        return

    lines = ["📦 <b>Oxirgi buyurtmalaringiz:</b>\n"]
    for order in orders:
        product = format_product_name(order["product_type"], order["quantity"])
        status = format_status(order["status"])
        lines.append(
            f"<b>#{order['id']}</b> | {product}\n"
            f"👤 Kimga: <code>{escape_html(order['target_username'])}</code> | "
            f"💵 {fmt_money(order['total_price'])}\n"
            f"📌 Holati: {status}\n"
        )
    if callback.message:
        await callback.message.answer("\n".join(lines), parse_mode="HTML")
    await callback.answer()


@router.message(F.text == BTN_PRICES)
async def show_prices(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    prices = await db.get_prices()
    star = prices["star_price"]
    text = (
        "📊 <b>Joriy narxlar ro'yxati</b>\n\n"
        f"⭐ <b>1 Star</b> = {fmt_money(star)}\n"
        f"• 50 Stars = {fmt_money(50 * star)}\n"
        f"• 100 Stars = {fmt_money(100 * star)}\n"
        f"• 250 Stars = {fmt_money(250 * star)}\n"
        f"• 500 Stars = {fmt_money(500 * star)}\n"
        f"• 1 000 Stars = {fmt_money(1000 * star)}\n\n"
        "💎 <b>Telegram Premium:</b>\n"
        f"• 3 oylik — <b>{fmt_money(prices['premium_3'])}</b>\n"
        f"• 6 oylik — <b>{fmt_money(prices['premium_6'])}</b>\n"
        f"• 12 oylik — <b>{fmt_money(prices['premium_12'])}</b>\n\n"
        f"📌 Minimal Stars xaridi: <b>{fmt_num(prices['min_stars'])} ta</b>"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(F.text == BTN_REFERRAL)
async def show_referral(message: Message, state: FSMContext, db: Database, bot: Bot) -> None:
    await state.clear()
    user = message.from_user
    if not user:
        return
    db_user, _ = await db.ensure_user(user.id, user.username, user.full_name)
    prices = await db.get_prices()
    ref_count = await db.get_referral_count(user.id)
    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={user.id}"

    text = (
        "🎁 <b>Referal dasturi</b>\n\n"
        "Do'stlaringizni botga taklif qiling va har bir do'stingizning birinchi "
        f"tasdiqlangan to'lovi uchun <b>{fmt_money(prices['referral_bonus'])}</b> bonus oling!\n\n"
        f"🔗 Sizning havolangiz:\n<code>{ref_link}</code>\n\n"
        f"👥 Taklif qilinganlar: <b>{ref_count}</b> ta\n"
        f"💰 Jami ishlangan bonus: <b>{fmt_money(db_user['referral_earnings'])}</b>"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(F.text == BTN_SUPPORT)
async def show_support(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    settings = await db.get_all_settings()
    support = escape_html(settings.get("support_username", "@admin"))
    text = (
        "☎️ <b>Qo'llab-quvvatlash xizmati</b>\n\n"
        f"Savollar, hamkorlik yoki buyurtma bo'yicha murojaat uchun:\n"
        f"👨‍💻 Admin: {support}\n\n"
        "⏰ Buyurtmalar odatda 1–10 daqiqa ichida bajariladi."
    )
    await message.answer(text, parse_mode="HTML")
