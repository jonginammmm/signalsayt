# Ehtimollik kalkulyatori va bankroll boti (Telegram)

Bot bashorat yoki signal bermaydi. O'yinlar tasodifiy raqam generatori bilan ishlaydi,
natijani oldindan bilib bo'lmaydi. Bot faqat ehtimollik hisoblaydi va pul sarfini nazorat qiladi.

## Imkoniyatlar
- Parol va admin tasdig'i (2 bosqichli kirish), eng ko'pi 5 foydalanuvchi
- Admin panel: foydalanuvchilarni ko'rish, o'chirish, so'rovlarni tasdiqlash, xabar yuborish
- Inline tugmalar, hamma bo'limda "Ortga"
- Apple of Fortune, Aviator, Wild West ehtimollik kalkulyatori
- Bankroll: natijalarni yozish va kunlik yo'qotish limiti
- Telegram ID ko'rsatish (/id), yordam (/help)

## Ishga tushirish
pip install -r requirements.txt
.env faylini yarating (.env.example ga qarang) va BOT_TOKEN ni yozing
python bot.py

Tokenni hech qachon kodga yozmang.
