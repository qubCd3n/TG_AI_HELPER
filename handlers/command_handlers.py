# -*- coding: utf-8 -*-
"""
Модуль с обработчиками команд бота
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


class CommandHandlers:
    """Класс с обработчиками команд бота"""
    
    def __init__(self, bot_instance):
        self.bot = bot_instance
        self.logger = logger
        self.texts = MessageTexts()
        self.keyboards = KeyboardManager()
        self.helpers = BotHelpers()
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /start"""
        user = update.effective_user
        user_id = user.id
        
        self.logger.info(f"User {user_id} started the bot")
        
        # Проверяем, является ли пользователь администратором
        is_admin = self.helpers.is_admin(user_id)
        
        # Проверяем, является ли пользователь новым
        existing_user = self.bot.db.get_user(user_id)
        is_new_user = existing_user is None
        
        # Получаем приветственное сообщение
        welcome_message = self.texts.get_welcome_message(user.first_name, is_admin)
        
        # Получаем клавиатуру
        reply_keyboard = self.keyboards.get_reply_keyboard(user_id)
        reply_markup = self.keyboards.get_main_menu_keyboard()
        
        # Отправляем основное сообщение
        await self.bot.send_info_message(
            update,
            welcome_message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
        
        # Отправляем сообщение с информацией о командах
        await update.message.reply_text(
            self.texts.get_info_messages()['commands_info'],
            reply_markup=reply_keyboard
        )
        
        # Если пользователь новый, отправляем дополнительное приветственное сообщение
        if is_new_user and not is_admin:
            welcome_info_message = self.texts.get_new_user_welcome(user.first_name)
            await self.bot.send_info_message(
                update,
                welcome_info_message,
                parse_mode=ParseMode.MARKDOWN
            )
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /help"""
        user_id = update.effective_user.id
        self.logger.info(f"User {user_id} requested help via command")
        
        help_text = self.texts.get_help_message()
        reply_markup = self.keyboards.get_back_keyboard()
        
        await self.bot.send_info_message(
            update,
            help_text,
            reply_markup=reply_markup
        )
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /status"""
        user_id = update.effective_user.id
        self.logger.info(f"User {user_id} requested status")
        
        # Получаем информацию о подписке
        subscription_data = self.bot.subscription_manager.get_user_subscription(user_id)
        
        if subscription_data:
            status_text = self.helpers.format_subscription_info(subscription_data)
        else:
            status_text = "❌ Подписка не найдена"
        
        reply_markup = self.keyboards.get_back_keyboard()
        
        await self.bot.send_info_message(
            update,
            status_text,
            reply_markup=reply_markup
        )
    
    async def reset_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /reset"""
        user_id = update.effective_user.id
        self.logger.info(f"User {user_id} reset context")
        
        # Сбрасываем контекст
        self.bot.db.clear_message_history(user_id)
        
        success_message = self.texts.get_success_messages()['context_reset']
        reply_markup = self.keyboards.get_back_keyboard()
        
        await self.bot.send_info_message(
            update,
            success_message,
            reply_markup=reply_markup
        )
    
    async def trial_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /trial"""
        user_id = update.effective_user.id
        self.logger.info(f"User {user_id} requested trial subscription")
        
        # Проверяем, использовал ли пользователь пробную подписку
        if self.bot.db.has_used_trial(user_id):
            error_message = self.texts.get_error_messages()['trial_used']
            reply_markup = self.keyboards.get_subscription_back_keyboard()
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
        
        await self.bot.send_info_message(
            update,
            message,
            reply_markup=reply_markup
        )
    
    async def admin_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /admin"""
        user_id = update.effective_user.id
        self.logger.info(f"User {user_id} requested admin panel")
        
        # Проверяем права администратора
        if not self.helpers.is_admin(user_id):
            error_message = "❌ У вас нет прав администратора"
            reply_markup = self.keyboards.get_back_keyboard()
        else:
            admin_message = """
🔧 **Админ-панель DeepSeek Bot**

Добро пожаловать в админ-панель!

**Доступные функции:**
• Просмотр статистики
• Управление пользователями
• Мониторинг системы

Выберите действие:
            """
            reply_markup = self.keyboards.get_admin_keyboard()
            message = admin_message
        
        await self.bot.send_info_message(
            update,
            message,
            reply_markup=reply_markup
        )
