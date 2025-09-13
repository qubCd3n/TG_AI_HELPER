# 🚀 Быстрая настройка DeepSeek Bot

## 1. Установка зависимостей
```bash
pip install -r requirements.txt
```

## 2. Настройка конфигурации
Создайте файл `.env` в корне проекта:
```env
TELEGRAM_TOKEN=your_bot_token_here
DEEPSEEK_API_KEY=your_deepseek_api_key_here
```

## 3. Запуск бота
```bash
python bot.py
```

## 📁 Структура проекта
- `bot.py` - основной файл бота
- `config.py` - конфигурация
- `database.py` - база данных SQLite
- `deepseek_api.py` - API DeepSeek
- `subscription_manager.py` - управление подписками
- `requirements.txt` - зависимости Python

## ⚠️ Важно
- Получите токен бота у @BotFather в Telegram
- Получите API ключ DeepSeek на их сайте
- Убедитесь, что Python 3.8+ установлен
