# -*- coding: utf-8 -*-
"""
Модуль с обработчиками callback-запросов бота
"""

from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

try:
    from config import ENABLE_LOGGING
except ImportError:
    ENABLE_LOGGING = True
from messages.texts import MessageTexts
from keyboards.keyboards import KeyboardManager
from utils.helpers import BotHelpers
import logging

# Настройка логирования
if ENABLE_LOGGING:
    logger = logging.getLogger(__name__)
else:
    logger = logging.getLogger(__name__)
    logger.disabled = True


class CallbackHandlers:
    """Класс с обработчиками callback-запросов бота"""
    
    def __init__(self, bot_instance):
        self.bot = bot_instance
        self.logger = logger
        self.texts = MessageTexts()
        self.keyboards = KeyboardManager()
        self.helpers = BotHelpers()
    
    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка callback-запросов"""
        query = update.callback_query
        user_id = query.from_user.id
        data = query.data
        
        self.logger.info(f"User {user_id} pressed button: {data}")
        
        # Подтверждаем получение callback
        await query.answer()
        
        # Обрабатываем различные callback-данные
        if data == "back_to_start":
            await self._handle_back_to_start(update, context)
        elif data == "show_plans":
            await self._handle_show_plans(update, context)
        elif data == "show_status":
            await self._handle_show_status(update, context)
        elif data == "show_help":
            await self._handle_show_help(update, context)
        elif data == "reset_context":
            await self._handle_reset_context(update, context)
        elif data == "get_trial":
            await self._handle_get_trial(update, context)
        elif data.startswith("subscribe_"):
            await self._handle_subscribe(update, context, data)
        elif data == "back_to_main_menu":
            await self._handle_back_to_main_menu(update, context)
        elif data == "close_menu":
            await self._handle_close_menu(update, context)
        else:
            await self._handle_unknown_callback(update, context, data)
    
    async def _handle_back_to_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка возврата в главное меню"""
        user = update.effective_user
        is_admin = self.helpers.is_admin(user.id)
        
        welcome_message = self.texts.get_main_menu_message(is_admin)
        reply_markup = self.keyboards.get_main_menu_keyboard()
        
        await self.bot.update_info_message(
            update,
            welcome_message,
            reply_markup=reply_markup
        )
    
    async def _handle_show_plans(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать планы подписки"""
        plans_text = """
💳 **Планы подписки DeepSeek Bot**

🔹 **Стартовый план**
• 100 запросов в день
• Текстовые сообщения
• Голосовые сообщения
• Кэширование ответов
• Поддержка 24/7

🔹 **Оптимальный план**
• 500 запросов в день
• Все функции Стартового
• Приоритетная обработка
• Расширенная история

🔹 **Суперплан**
• 2000 запросов в день
• Все функции Оптимального
• Максимальная скорость
• Персональная поддержка

Выберите план для подписки:
        """
        
        reply_markup = self.keyboards.get_subscription_plans_keyboard()
        
        await self.bot.update_info_message(
            update,
            plans_text,
            reply_markup=reply_markup
        )
    
    async def _handle_show_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать статус подписки"""
        user_id = update.effective_user.id
        
        # Получаем информацию о подписке
        subscription_data = self.bot.subscription_manager.get_user_subscription(user_id)
        
        if subscription_data:
            status_text = self.helpers.format_subscription_info(subscription_data)
        else:
            status_text = "❌ Подписка не найдена"
        
        reply_markup = self.keyboards.get_status_keyboard()
        
        await self.bot.update_info_message(
            update,
            status_text,
            reply_markup=reply_markup
        )
    
    async def _handle_show_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать помощь"""
        help_text = self.texts.get_help_message()
        reply_markup = self.keyboards.get_help_keyboard()
        
        await self.bot.update_info_message(
            update,
            help_text,
            reply_markup=reply_markup
        )
    
    async def _handle_reset_context(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Сбросить контекст"""
        user_id = update.effective_user.id
        
        # Сбрасываем контекст
        self.bot.db.clear_message_history(user_id)
        
        success_message = self.texts.get_success_messages()['context_reset']
        reply_markup = self.keyboards.get_back_keyboard()
        
        await self.bot.update_info_message(
            update,
            success_message,
            reply_markup=reply_markup
        )
    
    async def _handle_get_trial(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Получить пробную подписку"""
        user_id = update.effective_user.id
        
        # Проверяем, использовал ли пользователь пробную подписку
        if self.bot.db.has_used_trial(user_id):
            error_message = self.texts.get_error_messages()['trial_used']
            reply_markup = self.keyboards.get_subscription_back_keyboard()
            message = error_message
        else:
            # Активируем пробную подписку
            success = self.bot.subscription_manager.activate_trial_subscription(user_id)
            
            if success:
                success_message = self.texts.get_success_messages()['trial_activated']
                reply_markup = self.keyboards.get_back_keyboard()
                message = success_message
            else:
                error_message = "❌ Не удалось активировать пробную подписку"
                reply_markup = self.keyboards.get_subscription_back_keyboard()
                message = error_message
        
        await self.bot.update_info_message(
            update,
            message,
            reply_markup=reply_markup
        )
    
    async def _handle_subscribe(self, update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
        """Обработка подписки на план"""
        user_id = update.effective_user.id
        plan = data.replace("subscribe_", "")
        
        # Здесь должна быть логика активации подписки
        # Пока что просто показываем сообщение
        message = f"🔹 Подписка на план '{plan}' будет активирована в ближайшее время"
        reply_markup = self.keyboards.get_subscription_back_keyboard()
        
        await self.bot.update_info_message(
            update,
            message,
            reply_markup=reply_markup
        )
    
    async def _handle_back_to_main_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Возврат в главное меню"""
        user = update.effective_user
        is_admin = self.helpers.is_admin(user.id)
        
        welcome_message = self.texts.get_main_menu_message(is_admin)
        reply_markup = self.keyboards.get_main_menu_keyboard()
        
        await self.bot.update_info_message(
            update,
            welcome_message,
            reply_markup=reply_markup
        )
    
    async def _handle_close_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Закрыть меню"""
        await update.callback_query.delete_message()
    
    async def _handle_unknown_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
        """Обработка неизвестного callback"""
        self.logger.warning(f"Unknown callback data: {data}")
        
        error_message = "❌ Неизвестная команда"
        reply_markup = self.keyboards.get_back_keyboard()
        
        await self.bot.update_info_message(
            update,
            error_message,
            reply_markup=reply_markup
        )
