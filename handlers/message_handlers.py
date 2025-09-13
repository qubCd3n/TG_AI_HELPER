# -*- coding: utf-8 -*-
"""
Модуль с обработчиками сообщений бота
"""

from telegram import Update
from telegram.ext import ContextTypes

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


class MessageHandlers:
    """Класс с обработчиками сообщений бота"""
    
    def __init__(self, bot_instance):
        self.bot = bot_instance
        self.logger = logger
        self.texts = MessageTexts()
        self.keyboards = KeyboardManager()
        self.helpers = BotHelpers()
    
    async def handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка текстовых сообщений"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        self.logger.info(f"Processing message from user {user_id}: {message_text[:50]}...")
        
        # Проверяем, является ли сообщение командным
        if self.helpers.is_command_message(message_text):
            self.logger.info(f"Message '{message_text}' is command message, skipping")
            return
        
        # Проверяем доступ пользователя
        has_access, error_message = self.bot.subscription_manager.check_user_access(user_id)
        
        if not has_access:
            # Если у пользователя нет подписки, предлагаем пробную
            if not self.bot.db.has_used_trial(user_id):
                error_message += "\n\n🎁 У вас есть возможность получить пробную подписку 'Стартовый' на 12 часов! Используйте команду /trial"
            
            reply_markup = self.keyboards.get_subscription_back_keyboard()
            await self.bot.send_info_message(
                update,
                error_message,
                reply_markup=reply_markup
            )
            return
        
        try:
            # Проверяем кэш
            cached_response = self.bot.cache_manager.get_cached_response(message_text)
            if cached_response:
                self.logger.info(f"Cache hit for user {user_id}")
                await update.message.reply_text(
                    f"⚡ {cached_response}",
                    reply_markup=self.keyboards.get_reply_keyboard(user_id)
                )
                return
            
            # Отправляем сообщение о том, что бот обрабатывает запрос
            processing_message = await update.message.reply_text(
                self.texts.get_info_messages()['ai_thinking']
            )
            
            # Получаем ответ от ИИ
            response = await self.bot.handle_message_with_response(update, context)
            
            # Удаляем сообщение о обработке
            await processing_message.delete()
            
            # Отправляем ответ
            await update.message.reply_text(
                response,
                reply_markup=self.keyboards.get_reply_keyboard(user_id)
            )
            
        except Exception as e:
            self.logger.error(f"Error processing text message for user {user_id}: {e}")
            error_message = self.texts.get_error_messages()['processing_error']
            await update.message.reply_text(error_message)
    
    async def handle_voice_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка голосовых сообщений"""
        user_id = update.effective_user.id
        voice = update.message.voice
        
        self.logger.info(f"🎤 Processing voice message from user {user_id}, duration: {voice.duration} seconds, file_id: {voice.file_id}")
        
        try:
            # Проверяем доступ к голосовым функциям
            self.logger.info(f"Starting voice access check for user {user_id}")
            has_access, error_message = self.bot.subscription_manager.check_voice_access(user_id)
            self.logger.info(f"Voice access check for user {user_id}: has_access={has_access}, error={error_message}")
        except Exception as e:
            self.logger.error(f"Error checking voice access for user {user_id}: {e}")
            has_access, error_message = False, f"Ошибка проверки доступа: {str(e)}"
        
        if not has_access:
            self.logger.info(f"User {user_id} denied voice access: {error_message}")
            reply_markup = self.keyboards.get_subscription_back_keyboard()
            await self.bot.send_info_message(
                update,
                error_message,
                reply_markup=reply_markup
            )
            return
        
        # Отправляем сообщение о том, что бот обрабатывает запрос
        processing_message = await update.message.reply_text(
            self.texts.get_info_messages()['voice_processing']
        )
        
        try:
            # Распознаем речь
            recognized_text = self.bot.voice_integration.speech_to_text(voice.file_id)
            
            if not recognized_text:
                await processing_message.edit_text("❌ Не удалось распознать речь. Попробуйте еще раз.")
                return
            
            # Удаляем сообщение о обработке
            await processing_message.delete()
            
            # Отправляем распознанный текст пользователю
            await update.message.reply_text(
                f"🎤 Распознано: {recognized_text}",
                reply_markup=self.keyboards.get_reply_keyboard(user_id)
            )
            
            # Увеличиваем счетчик использования голосовых сообщений
            self.bot.db.increment_voice_usage(user_id)
            self.logger.info(f"Voice usage incremented for user {user_id}")
            
            # Обрабатываем распознанный текст как голосовое сообщение
            self.logger.info(f"🎤 Processing recognized text as voice message for user {user_id}")
            await self.bot.handle_voice_message_with_response(update, context)
            
        except Exception as e:
            self.logger.error(f"Error processing voice message for user {user_id}: {e}")
            await processing_message.edit_text("❌ Ошибка при обработке голосового сообщения. Попробуйте еще раз.")
    
    async def handle_unknown_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка неизвестных типов сообщений"""
        user_id = update.effective_user.id
        message_type = update.message.content_type
        
        self.logger.info(f"Received unknown message type '{message_type}' from user {user_id}")
        
        error_message = f"❌ Неподдерживаемый тип сообщения: {message_type}"
        await update.message.reply_text(error_message)
