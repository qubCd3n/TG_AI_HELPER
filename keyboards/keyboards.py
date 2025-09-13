# -*- coding: utf-8 -*-
"""
Модуль для создания клавиатур бота
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
try:
    from config import ENABLE_LOGGING
except ImportError:
    ENABLE_LOGGING = True
import logging

# Настройка логирования
if ENABLE_LOGGING:
    logger = logging.getLogger(__name__)
else:
    logger = logging.getLogger(__name__)
    logger.disabled = True


class KeyboardManager:
    """Класс для управления клавиатурами бота"""
    
    def __init__(self):
        self.logger = logger
    
    def get_reply_keyboard(self, user_id: int) -> ReplyKeyboardMarkup:
        """Создает основную клавиатуру бота"""
        keyboard = [
            [KeyboardButton("📝 Написать сообщение"), KeyboardButton("🎤 Голосовое сообщение")],
            [KeyboardButton("📊 Статус"), KeyboardButton("❓ Помощь")],
            [KeyboardButton("💳 Подписки"), KeyboardButton("⚙️ Настройки")]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    
    def get_main_menu_keyboard(self) -> InlineKeyboardMarkup:
        """Главное меню с основными функциями"""
        keyboard = [
            [InlineKeyboardButton("🎁 Пробная подписка", callback_data="get_trial")],
            [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
            [InlineKeyboardButton("📊 Статус подписки", callback_data="show_status")],
            [InlineKeyboardButton("♻️ Сбросить контекст", callback_data="reset_context")],
            [InlineKeyboardButton("❓ Помощь", callback_data="show_help")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def get_back_keyboard(self) -> InlineKeyboardMarkup:
        """Простая клавиатура с кнопкой 'Назад'"""
        keyboard = [
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def get_subscription_plans_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура с планами подписки"""
        keyboard = [
            [InlineKeyboardButton("🔹 Стартовый", callback_data="subscribe_starter")],
            [InlineKeyboardButton("🔹 Оптимальный", callback_data="subscribe_optimal")],
            [InlineKeyboardButton("🔹 Суперплан", callback_data="subscribe_superplan")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def get_subscription_back_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура для возврата к подпискам"""
        keyboard = [
            [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def get_help_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура для меню помощи"""
        keyboard = [
            [InlineKeyboardButton("♻️ Сбросить контекст", callback_data="reset_context")],
            [InlineKeyboardButton("🔙 Назад к помощи", callback_data="menu_help")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def get_status_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура для статуса подписки"""
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к статусу", callback_data="menu_status")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def get_subscription_menu_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура для меню подписок"""
        keyboard = [
            [InlineKeyboardButton("🔹 Стартовый", callback_data="subscribe_starter")],
            [InlineKeyboardButton("🔹 Оптимальный", callback_data="subscribe_optimal")],
            [InlineKeyboardButton("🔹 Суперплан", callback_data="subscribe_superplan")],
            [InlineKeyboardButton("🔙 Назад к подпискам", callback_data="menu_subscriptions")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def get_admin_keyboard(self) -> InlineKeyboardMarkup:
        """Клавиатура для админских функций"""
        keyboard = [
            [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")],
            [InlineKeyboardButton("👥 Пользователи", callback_data="admin_users")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        return InlineKeyboardMarkup(keyboard)
