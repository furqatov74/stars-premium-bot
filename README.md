# Telegram Stars & Premium Sotuvchi Bot (Web App'siz)

To'liq Telegram chat ichida (inline tugmalar va menyular orqali, **Web App / Mini App'siz**) ishlaydigan **Telegram Stars** va **Telegram Premium** sotish boti.

## Imkoniyatlar
- **Web App'siz toza Telegram interfeys**: faqat inline tugmalar, menyular va qadam-baqadam dialog (FSM).
- **Telegram Stars sotish**: tayyor paketlar (50–5000) yoki istalgan miqdorni qo'lda kiritish.
- **Telegram Premium sotish**: 3, 6 va 12 oylik tariflar.
- **Ikki xil to'lov usuli**:
  1. **Ichki balansdan** to'lash (oldindan hisobni to'ldirib).
  2. **To'g'ridan-to'g'ri karta orqali** to'lov (chek skrinshot/PDF yuborish).
- **Referal tizimi**: taklif qilingan do'stning birinchi tasdiqlangan to'lovida avtomatik bonus.
- **Admin panel (`/admin`)**:
  - Statistika (foydalanuvchilar, buyurtmalar, kunlik va jami tushum)
  - Kutilayotgan buyurtmalar va cheklarni 1 bosishda tasdiqlash / rad etish (balansdan to'langan buyurtma bekor qilinsa pul avtomatik qaytadi)
  - Narxlar, karta raqami, karta egasi va yordam username'ini botning o'zidan tahrirlash
  - Foydalanuvchi balansini boshqarish va bloklash
  - Barcha foydalanuvchilarga xabar yuborish (Broadcast)

## Ishga tushirish

1. `.env.example` faylidan nusxa olib `.env` yarating:
   ```powershell
   Copy-Item .env.example .env
   ```
2. `.env` ichida `BOT_TOKEN` va `ADMIN_IDS` (o'zingizning Telegram ID raqamingiz) ni kiriting.
3. Botni ishga tushiring:
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

## Testlarni ishga tushirish
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
