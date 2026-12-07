from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Database:
    """SQLite ma'lumotlar bazasi qatlami (tranzaksiya va atomar balans bilan)."""

    def __init__(self, db_path: str | Path, default_settings: dict[str, str] | None = None) -> None:
        self.db_path = Path(db_path)
        self.default_settings = default_settings or {}
        self._conn: aiosqlite.Connection | None = None
        self._lock = asyncio.Lock()

    async def init(self) -> None:
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(str(self.db_path))
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA foreign_keys = ON;")
        await self._conn.execute("PRAGMA journal_mode = WAL;")
        await self._create_tables()
        await self._seed_settings()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database hali ishga tushirilmagan (init() chaqirilmagan).")
        return self._conn

    async def _create_tables(self) -> None:
        await self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT NOT NULL,
                balance INTEGER NOT NULL DEFAULT 0,
                referred_by INTEGER NULL,
                referral_earnings INTEGER NOT NULL DEFAULT 0,
                referral_rewarded INTEGER NOT NULL DEFAULT 0,
                is_banned INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS topups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                receipt_file_id TEXT NOT NULL,
                receipt_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                admin_id INTEGER NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_type TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                target_username TEXT NOT NULL,
                total_price INTEGER NOT NULL,
                payment_method TEXT NOT NULL DEFAULT 'balance',
                receipt_file_id TEXT NULL,
                receipt_type TEXT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                admin_id INTEGER NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            );
            """
        )
        await self.conn.commit()

    async def _seed_settings(self) -> None:
        async with self._lock:
            for key, value in self.default_settings.items():
                await self.conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (key, str(value)),
                )
            await self.conn.commit()

    # -------------------- USERS --------------------

    async def ensure_user(
        self,
        user_id: int,
        username: str | None,
        full_name: str,
        referred_by: int | None = None,
    ) -> tuple[dict[str, Any], bool]:
        async with self._lock:
            cursor = await self.conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            if row is not None:
                await self.conn.execute(
                    "UPDATE users SET username = ?, full_name = ? WHERE user_id = ?",
                    (username, full_name, user_id),
                )
                await self.conn.commit()
                cursor = await self.conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
                updated = await cursor.fetchone()
                return dict(updated), False

            valid_referrer: int | None = None
            if referred_by and referred_by != user_id:
                ref_cur = await self.conn.execute(
                    "SELECT user_id FROM users WHERE user_id = ?", (referred_by,)
                )
                if await ref_cur.fetchone() is not None:
                    valid_referrer = referred_by

            now = _utc_now()
            await self.conn.execute(
                """
                INSERT INTO users (user_id, username, full_name, balance, referred_by, created_at)
                VALUES (?, ?, ?, 0, ?, ?)
                """,
                (user_id, username, full_name, valid_referrer, now),
            )
            await self.conn.commit()
            cursor = await self.conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            created = await cursor.fetchone()
            return dict(created), True

    async def get_user(self, user_id: int) -> dict[str, Any] | None:
        cursor = await self.conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def find_user(self, query: str) -> dict[str, Any] | None:
        cleaned = query.strip()
        if cleaned.isdigit():
            return await self.get_user(int(cleaned))
        username = cleaned.lstrip("@").lower()
        cursor = await self.conn.execute(
            "SELECT * FROM users WHERE LOWER(username) = ?", (username,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def list_all_user_ids(self) -> list[int]:
        cursor = await self.conn.execute("SELECT user_id FROM users WHERE is_banned = 0")
        rows = await cursor.fetchall()
        return [int(r["user_id"]) for r in rows]

    async def adjust_balance(self, user_id: int, delta: int) -> int | None:
        async with self._lock:
            cursor = await self.conn.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            if row is None:
                return None
            new_balance = int(row["balance"]) + delta
            if new_balance < 0:
                return None
            await self.conn.execute(
                "UPDATE users SET balance = ? WHERE user_id = ?", (new_balance, user_id)
            )
            await self.conn.commit()
            return new_balance

    async def set_user_banned(self, user_id: int, banned: bool) -> bool:
        async with self._lock:
            cur = await self.conn.execute(
                "UPDATE users SET is_banned = ? WHERE user_id = ?",
                (1 if banned else 0, user_id),
            )
            await self.conn.commit()
            return cur.rowcount > 0

    async def get_referral_count(self, user_id: int) -> int:
        cursor = await self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM users WHERE referred_by = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return int(row["cnt"]) if row else 0

    # -------------------- SETTINGS --------------------

    async def get_setting(self, key: str, default: str = "") -> str:
        cursor = await self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = await cursor.fetchone()
        if row is not None:
            return str(row["value"])
        return self.default_settings.get(key, default)

    async def get_all_settings(self) -> dict[str, str]:
        cursor = await self.conn.execute("SELECT key, value FROM settings")
        rows = await cursor.fetchall()
        merged = dict(self.default_settings)
        for row in rows:
            merged[str(row["key"])] = str(row["value"])
        return merged

    async def set_setting(self, key: str, value: str) -> None:
        async with self._lock:
            await self.conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, str(value)),
            )
            await self.conn.commit()

    async def get_prices(self) -> dict[str, int]:
        settings = await self.get_all_settings()
        return {
            "star_price": int(settings.get("star_price", "260")),
            "min_stars": int(settings.get("min_stars", "50")),
            "max_stars": int(settings.get("max_stars", "100000")),
            "premium_3": int(settings.get("premium_3", "180000")),
            "premium_6": int(settings.get("premium_6", "260000")),
            "premium_12": int(settings.get("premium_12", "460000")),
            "referral_bonus": int(settings.get("referral_bonus", "1000")),
        }

    # -------------------- TOPUPS --------------------

    async def create_topup(
        self,
        user_id: int,
        amount: int,
        receipt_file_id: str,
        receipt_type: str,
    ) -> int:
        now = _utc_now()
        async with self._lock:
            cur = await self.conn.execute(
                """
                INSERT INTO topups (user_id, amount, receipt_file_id, receipt_type, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'pending', ?, ?)
                """,
                (user_id, amount, receipt_file_id, receipt_type, now, now),
            )
            await self.conn.commit()
            return int(cur.lastrowid)

    async def get_topup(self, topup_id: int) -> dict[str, Any] | None:
        cursor = await self.conn.execute("SELECT * FROM topups WHERE id = ?", (topup_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def list_pending_topups(self, limit: int = 20) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            """
            SELECT t.*, u.username, u.full_name
            FROM topups t
            JOIN users u ON u.user_id = t.user_id
            WHERE t.status = 'pending'
            ORDER BY t.id ASC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    async def _try_reward_referrer(self, user_id: int) -> tuple[int | None, int]:
        """Foydalanuvchining birinchi tasdiqlangan to'lovida referal bonus beradi."""
        user_cur = await self.conn.execute(
            "SELECT referred_by, referral_rewarded FROM users WHERE user_id = ?", (user_id,)
        )
        user_row = await user_cur.fetchone()
        if not user_row or not user_row["referred_by"] or user_row["referral_rewarded"]:
            return None, 0

        bonus_cur = await self.conn.execute(
            "SELECT value FROM settings WHERE key = 'referral_bonus'"
        )
        bonus_row = await bonus_cur.fetchone()
        bonus = int(bonus_row["value"]) if bonus_row else int(
            self.default_settings.get("referral_bonus", "0")
        )
        if bonus <= 0:
            return None, 0

        referrer_id = int(user_row["referred_by"])
        await self.conn.execute(
            "UPDATE users SET referral_rewarded = 1 WHERE user_id = ?", (user_id,)
        )
        await self.conn.execute(
            "UPDATE users SET balance = balance + ?, referral_earnings = referral_earnings + ? WHERE user_id = ?",
            (bonus, bonus, referrer_id),
        )
        return referrer_id, bonus

    async def approve_topup(self, topup_id: int, admin_id: int) -> dict[str, Any] | None:
        now = _utc_now()
        async with self._lock:
            cur = await self.conn.execute(
                """
                UPDATE topups
                SET status = 'approved', admin_id = ?, updated_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (admin_id, now, topup_id),
            )
            if cur.rowcount == 0:
                await self.conn.rollback()
                return None

            topup_cur = await self.conn.execute("SELECT * FROM topups WHERE id = ?", (topup_id,))
            topup = dict(await topup_cur.fetchone())

            await self.conn.execute(
                "UPDATE users SET balance = balance + ? WHERE user_id = ?",
                (topup["amount"], topup["user_id"]),
            )
            referrer_id, bonus = await self._try_reward_referrer(int(topup["user_id"]))
            await self.conn.commit()

            user = await self.get_user(int(topup["user_id"]))
            topup["new_balance"] = user["balance"] if user else topup["amount"]
            topup["referral_awarded_to"] = referrer_id
            topup["referral_bonus"] = bonus
            return topup

    async def reject_topup(self, topup_id: int, admin_id: int) -> dict[str, Any] | None:
        now = _utc_now()
        async with self._lock:
            cur = await self.conn.execute(
                """
                UPDATE topups
                SET status = 'rejected', admin_id = ?, updated_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (admin_id, now, topup_id),
            )
            if cur.rowcount == 0:
                await self.conn.rollback()
                return None
            await self.conn.commit()
            return await self.get_topup(topup_id)

    # -------------------- ORDERS --------------------

    async def create_order_from_balance(
        self,
        user_id: int,
        product_type: str,
        quantity: int,
        target_username: str,
        total_price: int,
    ) -> tuple[int | None, str | None]:
        now = _utc_now()
        async with self._lock:
            cur = await self.conn.execute(
                """
                UPDATE users
                SET balance = balance - ?
                WHERE user_id = ? AND balance >= ?
                """,
                (total_price, user_id, total_price),
            )
            if cur.rowcount == 0:
                await self.conn.rollback()
                return None, "insufficient_balance"

            order_cur = await self.conn.execute(
                """
                INSERT INTO orders (
                    user_id, product_type, quantity, target_username,
                    total_price, payment_method, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'balance', 'pending', ?, ?)
                """,
                (user_id, product_type, quantity, target_username, total_price, now, now),
            )
            await self.conn.commit()
            return int(order_cur.lastrowid), None

    async def create_direct_order(
        self,
        user_id: int,
        product_type: str,
        quantity: int,
        target_username: str,
        total_price: int,
        receipt_file_id: str,
        receipt_type: str,
    ) -> int:
        now = _utc_now()
        async with self._lock:
            order_cur = await self.conn.execute(
                """
                INSERT INTO orders (
                    user_id, product_type, quantity, target_username,
                    total_price, payment_method, receipt_file_id, receipt_type,
                    status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'direct_card', ?, ?, 'awaiting_payment', ?, ?)
                """,
                (
                    user_id,
                    product_type,
                    quantity,
                    target_username,
                    total_price,
                    receipt_file_id,
                    receipt_type,
                    now,
                    now,
                ),
            )
            await self.conn.commit()
            return int(order_cur.lastrowid)

    async def get_order(self, order_id: int) -> dict[str, Any] | None:
        cursor = await self.conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def list_user_orders(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            """
            SELECT * FROM orders
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    async def list_pending_orders(self, limit: int = 20) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            """
            SELECT o.*, u.username, u.full_name
            FROM orders o
            JOIN users u ON u.user_id = o.user_id
            WHERE o.status IN ('pending', 'awaiting_payment')
            ORDER BY o.id ASC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    async def complete_order(self, order_id: int, admin_id: int) -> dict[str, Any] | None:
        now = _utc_now()
        async with self._lock:
            cur = await self.conn.execute(
                """
                UPDATE orders
                SET status = 'completed', admin_id = ?, updated_at = ?
                WHERE id = ? AND status IN ('pending', 'awaiting_payment')
                """,
                (admin_id, now, order_id),
            )
            if cur.rowcount == 0:
                await self.conn.rollback()
                return None

            order = await self.get_order(order_id)
            referrer_id = None
            bonus = 0
            if order and order["payment_method"] == "direct_card":
                referrer_id, bonus = await self._try_reward_referrer(int(order["user_id"]))
            await self.conn.commit()

            if order:
                order["referral_awarded_to"] = referrer_id
                order["referral_bonus"] = bonus
            return order

    async def cancel_order(self, order_id: int, admin_id: int) -> dict[str, Any] | None:
        now = _utc_now()
        async with self._lock:
            existing = await self.get_order(order_id)
            if not existing or existing["status"] not in ("pending", "awaiting_payment"):
                return None

            cur = await self.conn.execute(
                """
                UPDATE orders
                SET status = 'cancelled', admin_id = ?, updated_at = ?
                WHERE id = ? AND status IN ('pending', 'awaiting_payment')
                """,
                (admin_id, now, order_id),
            )
            if cur.rowcount == 0:
                await self.conn.rollback()
                return None

            refunded_amount = 0
            if existing["payment_method"] == "balance":
                refunded_amount = int(existing["total_price"])
                await self.conn.execute(
                    "UPDATE users SET balance = balance + ? WHERE user_id = ?",
                    (refunded_amount, existing["user_id"]),
                )

            await self.conn.commit()
            updated = await self.get_order(order_id)
            if updated:
                updated["refunded_amount"] = refunded_amount
            return updated

    # -------------------- STATS --------------------

    async def get_stats(self) -> dict[str, int]:
        today_prefix = _utc_now()[:10]
        cur = await self.conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM users) AS total_users,
                (SELECT COUNT(*) FROM orders) AS total_orders,
                (SELECT COUNT(*) FROM orders WHERE status = 'completed') AS completed_orders,
                (SELECT COUNT(*) FROM orders WHERE status IN ('pending', 'awaiting_payment')) AS pending_orders,
                (SELECT COUNT(*) FROM topups WHERE status = 'pending') AS pending_topups,
                (SELECT COALESCE(SUM(total_price), 0) FROM orders WHERE status = 'completed') AS total_revenue,
                (SELECT COALESCE(SUM(total_price), 0) FROM orders WHERE status = 'completed' AND created_at LIKE ?) AS today_revenue
            """,
            (f"{today_prefix}%",),
        )
        row = await cur.fetchone()
        return {k: int(row[k]) for k in row.keys()}
