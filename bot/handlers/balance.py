from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.database import Database
from bot.filters import NotBanned
from bot.keyboards import (
    BTN_TOPUP,
    MAIN_MENU_BUTTONS,
    admin_topup_action_kb,
    main_menu_kb,
    topup_amounts_kb,
)
from bot.states import TopupState
from bot.utils import escape_html, fmt_money, notify_admins

router = Router(name="balance")
router.message.filter(NotBanned())
router.callback_query.filter(NotBanned())

MIN_TOPUP = 5_000
MAX_TOPUP = 50_000_000


async def _send_card_instructions(target: Message, db: Database, amount: int, edit: bool = False) -> None:
    settings = await db.get_all_settings()
    text = (
        "💳 <b>Balansni to'ldirish</b>\n\n"
        f"💰 Summa: <b>{fmt_money(amount)}</b>\n"
        f"💳 Karta raqami: <code>{escape_html(settings['card_number'])}</code>\n"
        f"👤 Karta egasi: <b>{escape_html(settings['card_holder'])}</b>\n\n"
        "📸 Yuqoridagi kartaga o'tkazma qiling va <b>chek (rasm yoki PDF)</b> ni shu yerga yuboring:"
    )
    if edit:
        await target.edit_text(text, parse_mode="HTML")
    else:
        await target.answer(text, parse_mode="HTML")


@router.message(F.text == BTN_TOPUP)
async def start_topup_msg(message: Message, state: FSMContext, db: Database) -> None:
    await state.clear()
    if message.from_user:
        await db.ensure_user(
            message.from_user.id, message.from_user.username, message.from_user.full_name
        )
    await state.set_state(TopupState.choosing_amount)
    await message.answer(
        "💰 <b>Balansni to'ldirish</b>\n\n"
        "To'ldirmoqchi bo'lgan summani tanlang yoki o'zingiz kiriting:",
        reply_markup=topup_amounts_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "go_topup")
async def start_topup_cb(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    await state.clear()
    if callback.from_user:
        await db.ensure_user(
            callback.from_user.id, callback.from_user.username, callback.from_user.full_name
        )
    await state.set_state(TopupState.choosing_amount)
    if callback.message:
        await callback.message.answer(
            "💰 <b>Balansni to'ldirish</b>\n\n"
            "To'ldirmoqchi bo'lgan summani tanlang yoki o'zingiz kiriting:",
            reply_markup=topup_amounts_kb(),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(TopupState.choosing_amount, F.data.startswith("topup_amt:"))
async def cb_topup_preset(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    amount = int(callback.data.split(":", 1)[1])
    await state.update_data(amount=amount)
    await state.set_state(TopupState.waiting_receipt)
    if callback.message:
        await _send_card_instructions(callback.message, db, amount, edit=True)
    await callback.answer()


@router.callback_query(TopupState.choosing_amount, F.data == "topup_custom")
async def cb_topup_custom(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(TopupState.entering_custom_amount)
    if callback.message:
        await callback.message.edit_text(
            f"✏️ To'ldirish summasini so'mda kiriting (minimal {fmt_money(MIN_TOPUP)}):"
        )
    await callback.answer()


@router.message(TopupState.entering_custom_amount, ~F.text.in_(MAIN_MENU_BUTTONS))
async def msg_topup_custom_amount(message: Message, state: FSMContext, db: Database) -> None:
    raw = (message.text or "").strip().replace(" ", "")
    if not raw.isdigit():
        await message.answer("⚠️ Iltimos, faqat musbat son kiriting (masalan: 50000).")
        return

    amount = int(raw)
    if amount < MIN_TOPUP or amount > MAX_TOPUP:
        await message.answer(
            f"⚠️ Summa {fmt_money(MIN_TOPUP)} dan {fmt_money(MAX_TOPUP)} gacha bo'lishi kerak."
        )
        return

    await state.update_data(amount=amount)
    await state.set_state(TopupState.waiting_receipt)
    await _send_card_instructions(message, db, amount, edit=False)


@router.message(TopupState.waiting_receipt, F.photo | F.document)
async def msg_topup_receipt(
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
    amount = int(data["amount"])
    topup_id = await db.create_topup(
        user_id=user.id,
        amount=amount,
        receipt_file_id=file_id,
        receipt_type=file_type,
    )
    await state.clear()

    await message.answer(
        f"✅ <b>Chek #{topup_id} qabul qilindi!</b>\n\n"
        f"💰 Summa: <b>{fmt_money(amount)}</b>\n"
        "⏳ Admin tekshirib tasdiqlagach, balansingizga avtomatik qo'shiladi.",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )

    uname = f"@{escape_html(user.username)}" if user.username else "yo'q"
    admin_text = (
        f"🧾 <b>Balans to'ldirish so'rovi #{topup_id}</b>\n\n"
        f"👤 Foydalanuvchi: {escape_html(user.full_name)} ({uname})\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"💰 Summa: <b>{fmt_money(amount)}</b>"
    )
    await notify_admins(
        bot=bot,
        config=config,
        text=admin_text,
        reply_markup=admin_topup_action_kb(topup_id),
        file_id=file_id,
        file_type=file_type,
    )


@router.message(TopupState.waiting_receipt)
async def msg_invalid_topup_receipt(message: Message) -> None:
    await message.answer(
        "⚠️ Iltimos, to'lov chekini <b>rasm (skrinshot)</b> yoki <b>fayl (PDF)</b> ko'rinishida yuboring.\n"
        "Bekor qilish uchun /cancel bosing.",
        parse_mode="HTML",
    )
