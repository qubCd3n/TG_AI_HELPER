import os
from pathlib import Path

# Попытка импорта секретных данных из secrets.py
try:
    from secrets import (
        TELEGRAM_TOKEN, 
        DEEPSEEK_API_KEY, 
        ADMIN_USER_IDS,
        VOICE_ENABLED,
        DEFAULT_VOICE_LANGUAGE,
        VOICE_QUALITY,
        MAX_VOICE_DURATION,
        ENABLE_LOGGING
    )
    print("✅ Секретные данные загружены из secrets.py")
except ImportError:
    print("❌ Файл secrets.py не найден или содержит ошибки!")
    print("📝 Создайте файл secrets.py с вашими токенами и ID")
    print("📖 Пример содержимого:")
    print("""
TELEGRAM_TOKEN = "your_bot_token_here"
DEEPSEEK_API_KEY = "your_api_key_here"
ADMIN_USER_IDS = [123456789, 987654321]
VOICE_ENABLED = True
DEFAULT_VOICE_LANGUAGE = "ru"
VOICE_QUALITY = "medium"
MAX_VOICE_DURATION = 60
    """)
    # Устанавливаем значения по умолчанию
    TELEGRAM_TOKEN = None
    DEEPSEEK_API_KEY = None
    ADMIN_USER_IDS = []
    VOICE_ENABLED = True
    DEFAULT_VOICE_LANGUAGE = "ru"
    VOICE_QUALITY = "medium"
    MAX_VOICE_DURATION = 60

# DeepSeek API Configuration
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"

# User Types Configuration
USER_TYPES = {
    'regular': {
        'name': 'Обычный пользователь',
        'description': 'Пользователь без подписки',
        'daily_limit': 0,
        'monthly_limit': 0,
        'requests_per_minute': 0,
        'requests_per_hour': 0,
        'voice_daily_limit': 0
    },
    'starter': {
        'name': 'Стартовый',
        'description': 'Пробная подписка на 12 часов',
        'daily_limit': 15,
        'monthly_limit': 300,
        'requests_per_minute': 2,
        'requests_per_hour': 10,
        'voice_daily_limit': 3
    },
    'optimal': {
        'name': 'Оптимальный',
        'description': 'Оптимальный план подписки',
        'daily_limit': 30,
        'monthly_limit': 900,
        'requests_per_minute': 5,
        'requests_per_hour': 20,
        'voice_daily_limit': 10
    },
    'superplan': {
        'name': 'Суперплан',
        'description': 'Максимальный план подписки',
        'daily_limit': 100,
        'monthly_limit': 3000,
        'requests_per_minute': 10,
        'requests_per_hour': 50,
        'voice_daily_limit': 50
    }
}

# Subscription Plans Configuration
SUBSCRIPTION_PLANS = {
    'starter': {
        'name': 'Стартовый',
        'price': 199,
        'daily_limit': 15,
        'monthly_limit': 300,
        'requests_per_minute': 2,
        'requests_per_hour': 10,
        'voice_daily_limit': 3,
        'description': '15 запросов в сутки, 300 в месяц, 3 голосовых сообщения в сутки. Идеально для знакомства с ботом.'
    },
    'optimal': {
        'name': 'Оптимальный',
        'price': 399,
        'daily_limit': 30,
        'monthly_limit': 900,
        'requests_per_minute': 5,
        'requests_per_hour': 20,
        'voice_daily_limit': 10,
        'description': '30 запросов в сутки, 900 в месяц, 10 голосовых сообщений в сутки. Для активного использования.'
    },
    'superplan': {
        'name': 'Суперплан',
        'price': 799,
        'daily_limit': 100,
        'monthly_limit': 3000,
        'requests_per_minute': 10,
        'requests_per_hour': 50,
        'voice_daily_limit': 50,
        'description': '100 запросов в сутки, 3000 в месяц, 50 голосовых сообщений в сутки. Максимальные возможности.'
    }
}

# Database Configuration
DATABASE_PATH = 'bot_database.db'

# Bot Settings
MAX_MESSAGE_LENGTH = 4000
DEFAULT_MODEL = "deepseek-chat"

# Voice Response Settings
VOICE_RESPONSES_ENABLED = True
MAX_VOICE_RESPONSE_LENGTH = 2000  # Увеличено для более длинных ответов

# Caching Settings
CACHE_ENABLED = True
CACHE_TTL_HOURS = 24  # Время жизни кэша в часах
CACHE_MAX_SIZE = 1000  # Максимальное количество записей в кэше

# Rate Limiting Settings
RATE_LIMIT_ENABLED = True
RATE_LIMIT_WINDOW_MINUTES = 1  # Окно для подсчета запросов в минуту
RATE_LIMIT_WINDOW_HOURS = 1    # Окно для подсчета запросов в час

# Trial Subscription Settings
TRIAL_SUBSCRIPTION_ENABLED = True
TRIAL_SUBSCRIPTION_DURATION_HOURS = 12  # Длительность пробной подписки
TRIAL_SUBSCRIPTION_PLAN = 'starter'     # План для пробной подписки

# Logging Settings
try:
    ENABLE_LOGGING = ENABLE_LOGGING
except NameError:
    ENABLE_LOGGING = True  # По умолчанию логирование включено