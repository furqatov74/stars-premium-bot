from aiogram import Router

from bot.handlers import admin, balance, shop, start


def setup_routers() -> Router:
    root = Router(name="root")
    root.include_router(start.router)
    root.include_router(admin.router)
    root.include_router(shop.router)
    root.include_router(balance.router)
    return root
