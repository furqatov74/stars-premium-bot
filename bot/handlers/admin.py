from __future__ import annotations

import asyncio

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database import Database
from bot.filters import IsAdmin
from bot.keyboards import (
    MAIN_MENU_BUTTONS,
    admin_card_kb,
    admin_main_kb,
    admin_order_action_kb,
    admin_prices_kb,
    admin_topup_action_kb,
    admin_user_actions_kb,
)
from bot.states import AdminState
from bot.utils import escape_html, fmt_money, format_product_name

router = Router(name="admin")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

SETTING_PROMPTS = {
    "star_price": ("⭐ 1 Star narxini so'mda kiriting (masalan: 260):", True),
    "min_stars": ("⭐ Minimal Stars miqdorini kiriting (masalan: 50):", True),
    "premium_3": ("💎 3 oylik Premium narxini so'mda kiriting:", True),
    "premium_6": ("💎 6 oylik Premium narxini so'mda kiriting:", True),
    "premium_12": ("💎 12 oylik Premium narxini so'mda kiriting:", True),
    "referral_bonus": ("🎁 Referal bonus miqdorini so'mda kiriting (0 — o'chirish):", True),
    "card_number": ("💳 Yangi karta raqamini kiriting:", False),
    "card_holder": ("👤 Karta egasining ism-familiyasini kiriting:", False),
    "support_username": ("☎️ Qo'llab-quvvatlash @username ini kiriting:", False),
}


async def _update_admin_message(callback: CallbackQuery, suffix: str) -> None:
    msg = callback.message
    if not msg:
        return
    try:
        if msg.photo or msg.document:
            base = msg.caption or ""
            await msg.edit_caption(
                caption=f"{base}\n\n{suffix}",
                reply_markup=None,
                parse_mode="HTML",
            )
        else:
            base = msg.text or ""
            await msg.edit_text(
                text=f"{base}\n\n{suffix}",
                reply_markup=None,
                parse_mode="HTML",
            )
    except Exception:
        try:
            await msg.edit_reply_markup(reply_markup=None)
        except Exception:
            pass


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🛠 <b>Admin panel</b>\n\nKerakli bo'limni tanlang:",
        reply_markup=admin_main_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "adm:home")
async def cb_admin_home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.message:
        await callback.message.edit_text(
            "🛠 <b>Admin panel</b>\n\nKerakli bo'limni tanlang:",
            reply_markup=admin_main_kb(),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data == "adm:stats")
async def cb_admin_stats(callback: CallbackQuery, db: Database) -> None:
    stats = await db.get_stats()
    text = (
        "📊 <b>Bot statistikasi</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{stats['total_users']}</b>\n"
        f"📦 Jami buyurtmalar: <b>{stats['total_orders']}</b>\n"
        f"✅ Bajarilgan buyurtmalar: <b>{stats['completed_orders']}</b>\n"
        f"⏳ Kutilayotgan buyurtmalar: <b>{stats['pending_orders']}</b>\n"
        f"🧾 Kutilayotgan cheklar: <b>{stats['pending_topups']}</b>\n\n"
        f"💵 Bugungi tushum: <b>{fmt_money(stats['today_revenue'])}</b>\n"
        f"💰 Jami tushum: <b>{fmt_money(stats['total_revenue'])}</b>"
    )
    if callback.message:
        await callback.message.edit_text(text, reply_markup=admin_main_kb(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "adm:orders")
async def cb_admin_pending_orders(callback: CallbackQuery, db: Database) -> None:
    orders = await db.list_pending_orders(limit=10)
    if not orders:
        await callback.answer("⏳ Kutilayotgan buyurtmalar yo'q.", show_alert=True)
        return

    if callback.message:
        for order in orders:
            product = format_product_name(order["product_type"], order["quantity"])
            uname = f"@{escape_html(order['username'])}" if order["username"] else "yo'q"
            pay_label = "Balans" if order["payment_method"] == "balance" else "Karta cheki"
            text = (
                f"📦 <b>Buyurtma #{order['id']}</b>\n"
                f"Mahsulot: <b>{product}</b>\n"
                f"Kimga: <code>{escape_html(order['target_username'])}</code>\n"
                f"Summa: <b>{fmt_money(order['total_price'])}</b> ({pay_label})\n"
                f"Xaridor: {escape_html(order['full_name'])} ({uname}) [<code>{order['user_id']}</code>]"
            )
            if order.get("receipt_file_id") and order.get("receipt_type") == "photo":
                await callback.message.answer_photo(
                    photo=order["receipt_file_id"],
                    caption=text,
                    reply_markup=admin_order_action_kb(order["id"]),
                    parse_mode="HTML",
                )
            elif order.get("receipt_file_id") and order.get("receipt_type") == "document":
                await callback.message.answer_document(
                    document=order["receipt_file_id"],
                    caption=text,
                    reply_markup=admin_order_action_kb(order["id"]),
                    parse_mode="HTML",
                )
            else:
                await callback.message.answer(
                    text,
                    reply_markup=admin_order_action_kb(order["id"]),
                    parse_mode="HTML",
                )
    await callback.answer()


@router.callback_query(F.data == "adm:topups")
async def cb_admin_pending_topups(callback: CallbackQuery, db: Database) -> None:
    topups = await db.list_pending_topups(limit=10)
    if not topups:
        await callback.answer("🧾 Kutilayotgan cheklar yo'q.", show_alert=True)
        return

    if callback.message:
        for t in topups:
            uname = f"@{escape_html(t['username'])}" if t["username"] else "yo'q"
            caption = (
                f"🧾 <b>Chek #{t['id']}</b>\n"
                f"Foydalanuvchi: {escape_html(t['full_name'])} ({uname})\n"
                f"ID: <code>{t['user_id']}</code>\n"
                f"Summa: <b>{fmt_money(t['amount'])}</b>"
            )
            if t["receipt_type"] == "photo":
                await callback.message.answer_photo(
                    photo=t["receipt_file_id"],
                    caption=caption,
                    reply_markup=admin_topup_action_kb(t["id"]),
                    parse_mode="HTML",
                )
            else:
                await callback.message.answer_document(
                    document=t["receipt_file_id"],
                    caption=caption,
                    reply_markup=admin_topup_action_kb(t["id"]),
                    parse_mode="HTML",
                )
    await callback.answer()


# ==================== SETTINGS (PRICES & CARD) ====================


@router.callback_query(F.data == "adm:prices")
async def cb_admin_prices(callback: CallbackQuery, db: Database) -> None:
    settings = await db.get_all_settings()
    if callback.message:
        await callback.message.edit_text(
            "💲 <b>Narxlar sozlamasi</b>\n\nO'zgartirmoqchi bo'lgan bandni tanlang:",
            reply_markup=admin_prices_kb(settings),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data == "adm:card")
async def cb_admin_card(callback: CallbackQuery, db: Database) -> None:
    settings = await db.get_all_settings()
    if callback.message:
        await callback.message.edit_text(
            "💳 <b>Karta va Qo'llab-quvvatlash sozlamalari</b>\n\nTahrirlash uchun tanlang:",
            reply_markup=admin_card_kb(settings),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_set:"))
async def cb_admin_edit_setting(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":", 1)[1]
    if key not in SETTING_PROMPTS:
        await callback.answer("Noma'lum sozlama.", show_alert=True)
        return
    prompt, _ = SETTING_PROMPTS[key]
    await state.set_state(AdminState.editing_setting)
    await state.update_data(setting_key=key)
    if callback.message:
        await callback.message.answer(f"{prompt}\n\n(Bekor qilish: /cancel)")
    await callback.answer()


@router.message(AdminState.editing_setting, ~F.text.in_(MAIN_MENU_BUTTONS))
async def msg_admin_save_setting(message: Message, state: FSMContext, db: Database) -> None:
    data = await state.get_data()
    key = data["setting_key"]
    _, is_numeric = SETTING_PROMPTS[key]
    raw = (message.text or "").strip()

    if is_numeric:
        cleaned = raw.replace(" ", "")
        if not cleaned.isdigit():
            await message.answer("⚠️ Iltimos, faqat musbat butun son kiriting.")
            return
        val_int = int(cleaned)
        if key != "referral_bonus" and val_int <= 0:
            await message.answer("⚠️ Qiymat 0 dan katta bo'lishi kerak.")
            return
        value_to_save = str(val_int)
    else:
        if not raw:
            await message.answer("⚠️ Bo'sh qiymat kiritish mumkin emas.")
            return
        value_to_save = raw

    await db.set_setting(key, value_to_save)
    await state.clear()
    await message.answer(
        f"✅ <code>{key}</code> muvaffaqiyatli yangilandi: <b>{escape_html(value_to_save)}</b>",
        reply_markup=admin_main_kb(),
        parse_mode="HTML",
    )


# ==================== USER MANAGEMENT ====================


@router.callback_query(F.data == "adm:user")
async def cb_admin_find_user(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminState.finding_user)
    if callback.message:
        await callback.message.answer(
            "👤 Foydalanuvchining <b>Telegram ID</b> sini yoki <b>@username</b> ini yuboring\n"
            "(Bekor qilish: /cancel):",
            parse_mode="HTML",
        )
    await callback.answer()


@router.message(AdminState.finding_user, ~F.text.in_(MAIN_MENU_BUTTONS))
async def msg_admin_found_user(message: Message, state: FSMContext, db: Database) -> None:
    user = await db.find_user(message.text or "")
    if not user:
        await message.answer("❌ Bunday foydalanuvchi topilmadi. Qayta urinib ko'ring yoki /cancel bosing.")
        return

    await state.clear()
    uname = f"@{escape_html(user['username'])}" if user["username"] else "yo'q"
    status = "⛔ Bloklangan" if user["is_banned"] else "✅ Faol"
    await message.answer(
        f"👤 <b>Foydalanuvchi ma'lumotlari</b>\n\n"
        f"🆔 ID: <code>{user['user_id']}</code>\n"
        f"👤 Ism: {escape_html(user['full_name'])} ({uname})\n"
        f"💰 Balans: <b>{fmt_money(user['balance'])}</b>\n"
        f"📌 Holati: {status}",
        reply_markup=admin_user_actions_kb(user["user_id"], bool(user["is_banned"])),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("adm_u_bal:"))
async def cb_admin_user_balance(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = int(callback.data.split(":", 1)[1])
    await state.set_state(AdminState.adjusting_balance)
    await state.update_data(target_user_id=user_id)
    if callback.message:
        await callback.message.answer(
            f"💰 Foydalanuvchi (<code>{user_id}</code>) balansiga qo'shish yoki ayirish uchun summa kiriting.\n"
            "Masalan: <code>+50000</code> yoki <code>-10000</code>\n"
            "(Bekor qilish: /cancel):",
            parse_mode="HTML",
        )
    await callback.answer()


@router.message(AdminState.adjusting_balance, ~F.text.in_(MAIN_MENU_BUTTONS))
async def msg_admin_adjust_balance(message: Message, state: FSMContext, db: Database, bot: Bot) -> None:
    raw = (message.text or "").strip().replace(" ", "")
    try:
        delta = int(raw)
    except ValueError:
        await message.answer("⚠️ Noto'g'ri format. Masalan: +50000 yoki -10000 kiriting.")
        return

    data = await state.get_data()
    user_id = int(data["target_user_id"])
    new_bal = await db.adjust_balance(user_id, delta)
    if new_bal is None:
        await message.answer("❌ Xatolik: foydalanuvchi topilmadi yoki balans manfiy bo'lib qoladi.")
        return

    await state.clear()
    await message.answer(
        f"✅ Balans yangilandi! Yangi balans: <b>{fmt_money(new_bal)}</b>",
        reply_markup=admin_main_kb(),
        parse_mode="HTML",
    )
    try:
        sign = "+" if delta > 0 else ""
        await bot.send_message(
            chat_id=user_id,
            text=f"💳 Admin tomonidan balansingiz o'zgartirildi: <b>{sign}{fmt_money(delta)}</b>\n"
            f"💰 Joriy balans: <b>{fmt_money(new_bal)}</b>",
            parse_mode="HTML",
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("adm_u_ban:"))
async def cb_admin_user_ban(callback: CallbackQuery, db: Database) -> None:
    _, uid_str, ban_str = callback.data.split(":")
    user_id = int(uid_str)
    banned = ban_str == "1"
    await db.set_user_banned(user_id, banned)
    if callback.message:
        await callback.message.edit_reply_markup(
            reply_markup=admin_user_actions_kb(user_id, banned)
        )
    await callback.answer("⛔ Bloklandi" if banned else "🔓 Blokdan ochildi")


# ==================== BROADCAST ====================


@router.callback_query(F.data == "adm:broadcast")
async def cb_admin_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminState.waiting_broadcast)
    if callback.message:
        await callback.message.answer(
            "📢 Barcha foydalanuvchilarga yuboriladigan xabarni (matn, rasm yoki video) yuboring.\n"
            "Bekor qilish uchun /cancel bosing."
        )
    await callback.answer()


@router.message(AdminState.waiting_broadcast)
async def msg_admin_broadcast(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    user_ids = await db.list_all_user_ids()
    sent = 0
    failed = 0

    status_msg = await message.answer(f"📤 Xabar {len(user_ids)} ta foydalanuvchiga yuborilmoqda...")
    for uid in user_ids:
        try:
            await message.copy_to(chat_id=uid)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)

    await status_msg.edit_text(
        f"✅ <b>Xabar yuborish yakunlandi!</b>\n\n"
        f"📨 Yuborildi: <b>{sent}</b>\n"
        f"⚠️ Yuborilmadi: <b>{failed}</b>",
        parse_mode="HTML",
    )


# ==================== TOPUP & ORDER APPROVAL ====================


@router.callback_query(F.data.startswith("adm_topup:"))
async def cb_admin_topup_action(callback: CallbackQuery, db: Database, bot: Bot) -> None:
    _, action, id_str = callback.data.split(":")
    topup_id = int(id_str)
    admin_id = callback.from_user.id

    if action == "approve":
        res = await db.approve_topup(topup_id, admin_id)
        if not res:
            await callback.answer("⚠️ Bu chek allaqachon ko'rib chiqilgan!", show_alert=True)
            await _update_admin_message(callback, "ℹ️ Allaqachon ko'rib chiqilgan")
            return

        await _update_admin_message(
            callback, f"✅ Tasdiqlandi (Admin ID: <code>{admin_id}</code>)"
        )
        try:
            await bot.send_message(
                chat_id=res["user_id"],
                text=(
                    f"✅ <b>Hisobingiz {fmt_money(res['amount'])} ga to'ldirildi!</b>\n"
                    f"💰 Joriy balans: <b>{fmt_money(res['new_balance'])}</b>"
                ),
                parse_mode="HTML",
            )
        except Exception:
            pass

        if res.get("referral_awarded_to") and res.get("referral_bonus", 0) > 0:
            try:
                await bot.send_message(
                    chat_id=res["referral_awarded_to"],
                    text=(
                        f"🎁 Tabriklaymiz! Siz taklif qilgan do'stingiz to'lov qildi.\n"
                        f"Balansingizga <b>{fmt_money(res['referral_bonus'])}</b> referal bonus qo'shildi!"
                    ),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        await callback.answer("✅ Chek tasdiqlandi!")

    elif action == "reject":
        res = await db.reject_topup(topup_id, admin_id)
        if not res:
            await callback.answer("⚠️ Bu chek allaqachon ko'rib chiqilgan!", show_alert=True)
            await _update_admin_message(callback, "ℹ️ Allaqachon ko'rib chiqilgan")
            return

        await _update_admin_message(
            callback, f"❌ Rad etildi (Admin ID: <code>{admin_id}</code>)"
        )
        try:
            await bot.send_message(
                chat_id=res["user_id"],
                text=(
                    f"❌ <b>Chek #{topup_id} rad etildi.</b>\n"
                    "Agar bu xatolik bo'lsa, qo'llab-quvvatlash xizmatiga murojaat qiling."
                ),
                parse_mode="HTML",
            )
        except Exception:
            pass
        await callback.answer("❌ Chek rad etildi.")


@router.callback_query(F.data.startswith("adm_order:"))
async def cb_admin_order_action(callback: CallbackQuery, db: Database, bot: Bot) -> None:
    _, action, id_str = callback.data.split(":")
    order_id = int(id_str)
    admin_id = callback.from_user.id

    if action == "complete":
        order = await db.complete_order(order_id, admin_id)
        if not order:
            await callback.answer("⚠️ Bu buyurtma allaqachon yakunlangan!", show_alert=True)
            await _update_admin_message(callback, "ℹ️ Allaqachon yakunlangan")
            return

        await _update_admin_message(
            callback, f"✅ Bajarildi (Admin ID: <code>{admin_id}</code>)"
        )
        product = format_product_name(order["product_type"], order["quantity"])
        try:
            await bot.send_message(
                chat_id=order["user_id"],
                text=(
                    f"🎉 <b>Buyurtma #{order_id} bajarildi!</b>\n\n"
                    f"📦 Mahsulot: <b>{product}</b>\n"
                    f"👤 Qabul qiluvchi: <code>{escape_html(order['target_username'])}</code>\n\n"
                    "Xaridingiz uchun rahmat!"
                ),
                parse_mode="HTML",
            )
        except Exception:
            pass

        if order.get("referral_awarded_to") and order.get("referral_bonus", 0) > 0:
            try:
                await bot.send_message(
                    chat_id=order["referral_awarded_to"],
                    text=(
                        f"🎁 Tabriklaymiz! Siz taklif qilgan do'stingiz ilk xaridini amalga oshirdi.\n"
                        f"Balansingizga <b>{fmt_money(order['referral_bonus'])}</b> referal bonus qo'shildi!"
                    ),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        await callback.answer("✅ Buyurtma bajarildi!")

    elif action == "cancel":
        order = await db.cancel_order(order_id, admin_id)
        if not order:
            await callback.answer("⚠️ Bu buyurtma allaqachon yakunlangan!", show_alert=True)
            await _update_admin_message(callback, "ℹ️ Allaqachon yakunlangan")
            return

        await _update_admin_message(
            callback, f"❌ Bekor qilindi (Admin ID: <code>{admin_id}</code>)"
        )
        refund_note = ""
        if order.get("refunded_amount", 0) > 0:
            refund_note = f"\n💰 <b>{fmt_money(order['refunded_amount'])}</b> balansingizga qaytarildi."
        try:
            await bot.send_message(
                chat_id=order["user_id"],
                text=f"❌ <b>Buyurtma #{order_id} bekor qilindi.</b>{refund_note}",
                parse_mode="HTML",
            )
        except Exception:
            pass
        await callback.answer("❌ Buyurtma bekor qilindi.")
