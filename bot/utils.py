from __future__ import annotations

import html
import re
from typing import Iterable

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

from bot.config import Config

USERNAME_RE = re.compile(r"^@?[a-zA-Z0-9_]{5,32}$")

STAR_PRESETS = (50, 100, 150, 250, 500, 1000, 2500, 5000)
TOPUP_PRESETS = (20_000, 50_000, 100_000, 200_000, 500_000)

STATUS_LABELS = {
    "pending": "⏳ Kutilmoqda",
    "awaiting_payment": "🧾 To'lov tekshirilmoqda",
    "completed": "✅ Bajarildi",
    "cancelled": "❌ Bekor qilindi",
    "approved": "✅ Tasdiqlandi",
    "rejected": "❌ Rad etildi",
}


def fmt_money(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " so'm"


def fmt_num(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def normalize_username(raw: str) -> str | None:
    cleaned = raw.strip()
    if not USERNAME_RE.match(cleaned):
        return None
    return cleaned if cleaned.startswith("@") else f"@{cleaned}"


def escape_html(text: str | None) -> str:
    return html.escape(text or "")


def format_product_name(product_type: str, quantity: int) -> str:
    if product_type == "stars":
        return f"⭐ {fmt_num(quantity)} Telegram Stars"
    if product_type == "premium":
        return f"💎 Telegram Premium ({quantity} oy)"
    return f"{product_type} ({quantity})"


def format_status(status: str) -> str:
    return STATUS_LABELS.get(status, status)


async def notify_admins(
    bot: Bot,
    config: Config,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    file_id: str | None = None,
    file_type: str | None = None,
) -> None:
    targets: Iterable[int]
    if config.admin_chat_id:
        targets = (config.admin_chat_id,)
    else:
        targets = config.admin_ids

    for chat_id in targets:
        try:
            if file_id and file_type == "photo":
                await bot.send_photo(
                    chat_id=chat_id,
                    photo=file_id,
                    caption=text,
                    reply_markup=reply_markup,
                    parse_mode="HTML",
                )
            elif file_id and file_type == "document":
                await bot.send_document(
                    chat_id=chat_id,
                    document=file_id,
                    caption=text,
                    reply_markup=reply_markup,
                    parse_mode="HTML",
                )
            else:
                await bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    reply_markup=reply_markup,
                    parse_mode="HTML",
                )
        except Exception:
            # Bir admin botni bloklagan bo'lsa ham boshqalariga yuborishda davom etadi
            continue
