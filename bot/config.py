from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def _parse_admin_ids(raw: str) -> tuple[int, ...]:
    ids: list[int] = []
    for part in raw.split(","):
        cleaned = part.strip()
        if cleaned:
            try:
                ids.append(int(cleaned))
            except ValueError as exc:
                raise ValueError(f"Noto'g'ri ADMIN_IDS qiymati: {cleaned!r}") from exc
    return tuple(dict.fromkeys(ids))


def _parse_optional_int(raw: str | None) -> int | None:
    if not raw or not raw.strip():
        return None
    return int(raw.strip())


@dataclass(frozen=True)
class Config:
    """Bot konfiguratsiyasi."""

    bot_token: str
    admin_ids: tuple[int, ...] = field(default_factory=tuple)
    admin_chat_id: int | None = None
    db_path: Path = Path("data/bot.db")
    default_star_price: int = 260
    default_premium_3: int = 180_000
    default_premium_6: int = 260_000
    default_premium_12: int = 460_000
    default_card_number: str = "8600 0000 0000 0000"
    default_card_holder: str = "ADMIN NAME"
    default_support_username: str = "@admin"
    default_referral_bonus: int = 1000

    @classmethod
    def from_env(cls, env_path: str | Path | None = None) -> "Config":
        load_dotenv(dotenv_path=env_path)
        bot_token = os.getenv("BOT_TOKEN", "").strip()
        if not bot_token:
            raise ValueError("BOT_TOKEN .env faylida ko'rsatilishi shart.")

        return cls(
            bot_token=bot_token,
            admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
            admin_chat_id=_parse_optional_int(os.getenv("ADMIN_CHAT_ID")),
            db_path=Path(os.getenv("DB_PATH", "data/bot.db")),
            default_star_price=int(os.getenv("DEFAULT_STAR_PRICE", "260")),
            default_premium_3=int(os.getenv("DEFAULT_PREMIUM_3", "180000")),
            default_premium_6=int(os.getenv("DEFAULT_PREMIUM_6", "260000")),
            default_premium_12=int(os.getenv("DEFAULT_PREMIUM_12", "460000")),
            default_card_number=os.getenv("DEFAULT_CARD_NUMBER", "8600 0000 0000 0000").strip(),
            default_card_holder=os.getenv("DEFAULT_CARD_HOLDER", "ADMIN NAME").strip(),
            default_support_username=os.getenv("DEFAULT_SUPPORT_USERNAME", "@admin").strip(),
            default_referral_bonus=int(os.getenv("DEFAULT_REFERRAL_BONUS", "1000")),
        )

    def default_settings_map(self) -> dict[str, str]:
        return {
            "star_price": str(self.default_star_price),
            "min_stars": "50",
            "max_stars": "100000",
            "premium_3": str(self.default_premium_3),
            "premium_6": str(self.default_premium_6),
            "premium_12": str(self.default_premium_12),
            "card_number": self.default_card_number,
            "card_holder": self.default_card_holder,
            "support_username": self.default_support_username,
            "referral_bonus": str(self.default_referral_bonus),
        }
