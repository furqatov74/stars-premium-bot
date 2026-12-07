from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.database import Database


class IsAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery, config: Config) -> bool:
        user = event.from_user
        return bool(user and user.id in config.admin_ids)


class NotBanned(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery, db: Database, config: Config) -> bool:
        user = event.from_user
        if not user:
            return False
        if user.id in config.admin_ids:
            return True
        db_user = await db.get_user(user.id)
        if db_user and db_user.get("is_banned"):
            if isinstance(event, Message):
                await event.answer("⛔ Sizning hisobingiz bloklangan. Qo'llab-quvvatlashga murojaat qiling.")
            elif isinstance(event, CallbackQuery):
                await event.answer("⛔ Sizning hisobingiz bloklangan.", show_alert=True)
            return False
        return True
