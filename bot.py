import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from telegram.constants import ParseMode

from config import TELEGRAM_TOKEN, ADMIN_USER_IDS, MAX_MESSAGE_LENGTH, VOICE_RESPONSES_ENABLED, MAX_VOICE_RESPONSE_LENGTH
from database import Database
from deepseek_api import DeepSeekAPI
from subscription_manager import SubscriptionManager
from voice_integration import VoiceIntegration
from cache_manager import CacheManager
from rate_limiter import RateLimiter

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class DeepSeekBot:
    def __init__(self):
        logger.info("Initializing DeepSeek Bot...")
        self.db = Database()
        self.subscription_manager = SubscriptionManager(self.db)
        self.deepseek_api = DeepSeekAPI()
        self.voice_integration = VoiceIntegration()
        self.cache_manager = CacheManager(self.db)
        self.rate_limiter = RateLimiter(self.db)
        
        # Список командных сообщений, которые не должны сохраняться в БД
        self.command_messages = [
            "🔙 Назад", "🔙 Закрыть меню",
            "Профиль", "Сброс контекста", "Помощь", 
            "Статус подписки", "Моя статистика", "Подписки",
            "Настройки", "Обратная связь"
        ]
        
        # Проверяем наличие токена
        if not TELEGRAM_TOKEN:
            raise ValueError("TELEGRAM_TOKEN не настроен. Создайте файл .env и добавьте TELEGRAM_TOKEN=your_bot_token")
        
        # Инициализация бота
        self.application = Application.builder().token(TELEGRAM_TOKEN).build()
        self.setup_handlers()
        
        # Очищаем старые ссылки на сообщения при запуске
        
        # Добавляем post_init для запуска периодической очистки
        self.application.post_init = self.start_periodic_cleanup
        logger.info("DeepSeek Bot initialized successfully")
    
    async def periodic_cleanup(self):
        """Периодически очищает старые ссылки на сообщения, кэш и лимиты"""
        logger.info("Periodic cleanup task started")
        while True:
            try:
                # Очищаем каждые 30 минут
                await asyncio.sleep(1800)
                logger.info("Starting periodic cleanup cycle...")
                
                logger.info("Cleared old message references")
                
                # Очищаем старый кэш
                self.cache_manager.cleanup_old_cache()
                logger.info("Cleaned up old cache")
                
                # Очищаем старые записи лимитов
                self.rate_limiter.cleanup_old_records()
                logger.info("Cleaned up old rate limit records")
                
                logger.info("Periodic cleanup cycle completed successfully")
            except Exception as e:
                logger.error(f"Error in periodic cleanup: {e}")
    
    def get_reply_keyboard(self, user_id):
        """Создает постоянные кнопки рядом с чатом"""
        # Убираем все кнопки - пользователь будет использовать команды из списка
        keyboard = []
        logger.info(f"Created empty keyboard for user {user_id}")
        
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    
    def is_command_message(self, message_text: str) -> bool:
        """Проверяет, является ли сообщение командным (не должно сохраняться в БД)"""
        return message_text in self.command_messages
    
    async def send_info_message(self, update: Update, text: str, reply_markup=None, parse_mode=None):
        """Отправляет информационное сообщение в чат"""
        user_id = update.effective_user.id
        
        # Отправляем новое сообщение в чат (не как ответ на команду)
        message = await update.get_bot().send_message(
            chat_id=update.effective_chat.id,
            text=text,
            reply_markup=reply_markup,
            parse_mode=parse_mode
        )
        
        logger.info(f"Sent new info message for user {user_id}")
        
        return message
    
    async def update_info_message(self, update: Update, text: str, reply_markup=None, parse_mode=None):
        """Отправляет информационное сообщение"""
        return await self.send_info_message(update, text, reply_markup, parse_mode)
    
    def setup_handlers(self):
        """Настройка обработчиков команд"""
        logger.info("Setting up bot handlers...")
        
        # Основные команды
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("subscribe", self.subscribe_command))
        self.application.add_handler(CommandHandler("trial", self.trial_command))
        self.application.add_handler(CommandHandler("plans", self.plans_command))
        self.application.add_handler(CommandHandler("status", self.status_command))
        self.application.add_handler(CommandHandler("stats", self.stats_command))
        self.application.add_handler(CommandHandler("reset", self.reset_command))
        
        # Админские команды
        self.application.add_handler(CommandHandler("admin", self.admin_command))
        self.application.add_handler(CommandHandler("add_subscription", self.add_subscription_command))
        self.application.add_handler(CommandHandler("test_api", self.test_api_command))
        self.application.add_handler(CommandHandler("voice_settings", self.voice_settings_command))
        self.application.add_handler(CommandHandler("users", self.users_command))
        
        # Команды из BotFather
        self.application.add_handler(CommandHandler("command1", self.command1_handler))
        self.application.add_handler(CommandHandler("command2", self.command2_handler))
        self.application.add_handler(CommandHandler("command3", self.command3_handler))
        self.application.add_handler(CommandHandler("command4", self.command4_handler))
        self.application.add_handler(CommandHandler("command5", self.command5_handler))
        self.application.add_handler(CommandHandler("command6", self.command6_handler))
        self.application.add_handler(CommandHandler("command7", self.command7_handler))
        self.application.add_handler(CommandHandler("command8", self.command8_handler))
        
        # Обработка сообщений
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        
        # Обработка голосовых сообщений
        self.application.add_handler(MessageHandler(filters.VOICE, self.handle_voice_message))
        
        # Обработка callback запросов
        self.application.add_handler(CallbackQueryHandler(self.handle_callback))
        
        logger.info("Bot handlers setup completed")
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /start"""
        user = update.effective_user
        user_id = user.id
        
        logger.info(f"User {user_id} (@{user.username}) started the bot")
        
        # Проверяем, является ли пользователь новым
        existing_user = self.db.get_user(user_id)
        is_new_user = existing_user is None
        
        # Добавляем пользователя в базу данных
        logger.info(f"Adding user to database: {user_id}, username={user.username}, first_name={user.first_name}, last_name={user.last_name}")
        self.db.add_user(
            user_id=user_id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name
        )
        logger.info(f"User added to database: {user_id}")
        
        # Проверяем, является ли пользователь администратором
        is_admin = user_id in ADMIN_USER_IDS
        
        if is_admin:
            welcome_message = f"""
🤖 **Добро пожаловать в DeepSeek Bot!**

Привет, {user.first_name}! 👋

🔧 **Статус:** Администратор
🎯 **Доступ:** Безлимитный (полный доступ к ИИ)

Этот бот предоставляет доступ к мощному ИИ DeepSeek для решения различных задач.

📋 **Навигация:**
• Используйте команды из списка для доступа к функциям бота
• Используйте меню для быстрого доступа к функциям бота
• Пролистывайте подпункты в каждом разделе

🎤 **Голосовые функции:**
• Отправьте голосовое сообщение для распознавания речи
• Бот автоматически обработает ваш голосовой запрос

💡 **Примечание:** У вас есть полный доступ к боту без ограничений!

Начните с использования команд из списка или выберите действие ниже:
            """
        else:
            welcome_message = f"""
🤖 **Добро пожаловать в DeepSeek Bot!**

Привет, {user.first_name}! 👋

Этот бот предоставляет доступ к мощному ИИ DeepSeek для решения различных задач.

📋 **Навигация:**
• Используйте команды из списка для доступа к функциям бота
• Используйте меню для быстрого доступа к функциям бота
• Пролистывайте подпункты в каждом разделе

**Для начала работы:**
1. Получите пробную подписку: /trial (12 часов бесплатно!)
2. Или выберите план подписки через меню
3. Начните общение с ИИ!

🎤 **Голосовые функции:**
• Отправьте голосовое сообщение для распознавания речи
• Бот автоматически обработает ваш голосовой запрос

💾 **Кэширование:**
• Повторные вопросы получают мгновенные ответы из кэша
• Это экономит время и снижает затраты

Начните с использования команд из списка или выберите действие ниже:
            """
        
        # Если пользователь новый, отправляем дополнительное приветственное сообщение
        if is_new_user and not is_admin:
            welcome_info_message = f"""
🎉 **Добро пожаловать в наш бот, {user.first_name}!**

Мы рады видеть вас здесь! Этот бот поможет вам:

🤖 **Общаться с ИИ** - задавайте любые вопросы и получайте умные ответы
🎤 **Использовать голосовые сообщения** - просто говорите, и бот поймет вас
💾 **Экономить время** - повторные вопросы получают мгновенные ответы из кэша
📊 **Отслеживать статистику** - следите за своими запросами и использованием

**🚀 Начните прямо сейчас:**
1. Получите бесплатную пробную подписку на 12 часов
2. Или выберите подходящий план подписки
3. Начните общение с ИИ!

**💡 Совет:** Используйте команды из меню для быстрого доступа к функциям бота.

Удачи в использовании! 🎯
            """
            
            # Отправляем приветственное сообщение
            await self.send_info_message(
                update,
                welcome_info_message,
                parse_mode=ParseMode.MARKDOWN
            )
        
        # Отправляем постоянные кнопки рядом с чатом
        reply_keyboard = self.get_reply_keyboard(user_id)
        
        keyboard = [
            [InlineKeyboardButton("🎁 Пробная подписка", callback_data="get_trial")],
            [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
            [InlineKeyboardButton("📊 Статус подписки", callback_data="show_status")],
            [InlineKeyboardButton("♻️ Сбросить контекст", callback_data="reset_context")],
            [InlineKeyboardButton("❓ Помощь", callback_data="show_help")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Удаляем предыдущее информационное сообщение, если оно есть
        await self.delete_previous_info_message(user_id)
        
        # Отправляем основное сообщение как информационное
        await self.update_info_message(
            update,
            welcome_message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
        
        # Отправляем сообщение с информацией о командах (это сообщение не будет удаляться)
        await update.message.reply_text(
            "💡 Используйте команды из списка для доступа к функциям бота:",
            reply_markup=reply_keyboard
        )
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /help"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested help via command")
        
        help_text = """📚 Справка по использованию бота

Основные команды:
• /start — Запуск бота
• /help — Эта справка
• /trial — Пробная подписка (12 часов бесплатно!)
• /plans — Просмотр планов подписки
• /subscribe <код_плана> — Покупка подписки
• /status — Информация о вашей подписке
• /stats — Ваша статистика использования
• /reset — Сбросить контекст

Как использовать:
1. Получите пробную подписку: /trial
2. Или купите подписку: /subscribe starter (или другой план)
3. Отправляйте любые сообщения боту (текст или голос)
4. Получайте ответы от ИИ DeepSeek

🎤 **Голосовые функции:**
• Отправьте голосовое сообщение для распознавания речи
• Бот автоматически обработает ваш голосовой запрос

💾 **Кэширование:**
• Повторные вопросы получают мгновенные ответы из кэша
• Это экономит время и снижает затраты на API

Примеры использования:
• Напиши стихотворение о весне
• Объясни квантовую физику простыми словами
• Помоги решить математическую задачу
• Напиши код на Python для парсинга сайта

Ограничения:
• Максимальная длина сообщения: 4000 символов
• Лимиты зависят от выбранного плана подписки
• Лимиты по времени: запросы в минуту/час

Поддержка:
Если у вас возникли вопросы, обратитесь к администратору."""
        
        keyboard = [
            [InlineKeyboardButton("♻️ Сбросить контекст", callback_data="reset_context")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Удаляем предыдущее информационное сообщение перед показом нового
        await self.delete_previous_info_message(user_id)
        
        await self.update_info_message(update, help_text, reply_markup=reply_markup)
    
    async def plans_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /plans"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested plans via command")
        plans_message = self.subscription_manager.format_subscription_plans()
        
        keyboard = [
            [InlineKeyboardButton("🔹 Стартовый", callback_data="subscribe_starter")],
            [InlineKeyboardButton("🔹 Оптимальный", callback_data="subscribe_optimal")],
            [InlineKeyboardButton("🔹 Суперплан", callback_data="subscribe_superplan")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, plans_message, reply_markup=reply_markup)
    
    async def subscribe_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /subscribe"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested subscription via command")
        
        if not context.args:
            logger.info(f"User {user_id} did not specify plan code")
            keyboard = [
                [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Укажите код плана подписки!\n\n"
                "Пример: /subscribe basic\n"
                "Используйте /plans для просмотра доступных планов.",
                reply_markup=reply_markup
            )
            return
        
        plan_code = context.args[0].lower()
        logger.info(f"User {user_id} requested subscription for plan: {plan_code}")
        
        if plan_code not in self.subscription_manager.get_available_plans():
            keyboard = [
                [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                f"❌ Неизвестный план: {plan_code}\n\n"
                "Используйте /plans для просмотра доступных планов.",
                reply_markup=reply_markup
            )
            return
        
                    # Здесь должна быть интеграция с платежной системой
            # Пока что просто добавляем подписку
            logger.info(f"Adding subscription via callback for user {user_id}: plan={plan_code}")
            success = self.subscription_manager.add_subscription(user_id, plan_code)
            logger.info(f"Subscription callback result for user {user_id}: {success}")
            
            if success:
                plan = self.subscription_manager.get_available_plans()[plan_code]
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await self.update_info_message(
                    update,
                    f"✅ **Подписка успешно оформлена!**\n\n"
                    f"🎯 План: {plan['name']}\n"
                    f"📅 Длительность: 30 дней\n"
                    f"📝 {plan['description']}\n\n"
                    f"Теперь вы можете использовать бота! Отправьте любое сообщение.",
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=reply_markup
                )
            else:
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await self.update_info_message(
                    update,
                    "❌ Ошибка при оформлении подписки. Попробуйте позже или обратитесь к администратору.",
                    reply_markup=reply_markup
                )
    
    async def trial_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /trial - получение пробной подписки"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested trial subscription via command")
        
        # Проверяем, не использовал ли пользователь уже пробную подписку
        if self.db.has_used_trial(user_id):
            keyboard = [
                [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Вы уже использовали пробную подписку.\n\n"
                "Выберите один из доступных планов подписки для продолжения использования бота.",
                reply_markup=reply_markup
            )
            return
        
        # Проверяем, есть ли у пользователя активная подписка
        subscription = self.db.get_active_subscription(user_id)
        if subscription:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "✅ У вас уже есть активная подписка!\n\n"
                "Используйте /status для просмотра информации о вашей подписке.",
                reply_markup=reply_markup
            )
            return
        
        # Добавляем пробную подписку
        logger.info(f"Adding trial subscription for user {user_id}")
        success = self.subscription_manager.add_trial_subscription(user_id)
        logger.info(f"Trial subscription result for user {user_id}: {success}")
        
        if success:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "🎉 **Пробная подписка активирована!**\n\n"
                "🎯 План: Стартовый (пробный)\n"
                "⏰ Длительность: 12 часов\n"
                "📊 Лимиты: 15 запросов в сутки, 300 в месяц\n\n"
                "Теперь вы можете использовать бота! Отправьте любое сообщение.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup
            )
        else:
            keyboard = [
                [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Ошибка при активации пробной подписки. Попробуйте позже или обратитесь к администратору.",
                reply_markup=reply_markup
            )
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /status"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested status via command")
        logger.info(f"Getting status for user {user_id}")
        status_message = self.subscription_manager.format_limits_message(user_id)
        logger.info(f"Status message for user {user_id}: {status_message}")
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, status_message, reply_markup=reply_markup)

    async def reset_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /reset — сброс контекста диалога"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested context reset via command")
        
        try:
            # Очищаем историю сообщений
            self.db.clear_message_history(user_id)
            logger.info(f"Reset context for user {user_id}")
            
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "♻️ Контекст диалога сброшен! Теперь бот будет отвечать без учета предыдущих сообщений.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"Error resetting context for user {user_id}: {e}")
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Ошибка при сбросе контекста. Попробуйте позже.",
                reply_markup=reply_markup
            )
    
    async def stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /stats"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested stats via command")
        stats = self.db.get_user_stats(user_id)
        
        # Проверяем, является ли пользователь администратором
        is_admin = user_id in ADMIN_USER_IDS
        
        if is_admin:
            stats_message = f"""
🔧 **Статистика администратора**

💬 **Всего сообщений:** {stats['total_messages']}
🔤 **Всего токенов:** {stats['total_tokens']}
📈 **Сегодня:** {stats['today_usage']} сообщений
📊 **Этот месяц:** {stats['monthly_usage']} сообщений

🎯 **Статус:** Администратор (безлимитный доступ)
💡 **Примечание:** У вас есть полный доступ к боту без ограничений
            """
        else:
            stats_message = f"""
📊 **Ваша статистика**

💬 **Всего сообщений:** {stats['total_messages']}
🔤 **Всего токенов:** {stats['total_tokens']}
📈 **Сегодня:** {stats['today_usage']} сообщений
📊 **Этот месяц:** {stats['monthly_usage']} сообщений

Используйте `/status` для информации о лимитах подписки.
            """
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, stats_message, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)
    
    async def admin_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка админской команды /admin"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested admin panel via command")
        
        if user_id not in ADMIN_USER_IDS:
            logger.warning(f"User {user_id} attempted to access admin panel without permission")
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ У вас нет доступа к админским функциям.",
                reply_markup=reply_markup
            )
            return
        
        admin_message = """
🔧 **Админская панель**

**Доступные команды:**
• `/add_subscription <user_id> <plan_type>` - Добавить подписку пользователю
• `/test_api` - Тестировать подключение к DeepSeek API
• `/voice_settings` - Настройки голосовых функций

**Статистика:**
• Всего пользователей: [будет добавлено]
• Активных подписок: [будет добавлено]
        """
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, admin_message, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)
    
    async def add_subscription_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка админской команды добавления подписки"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested add subscription via command")
        
        if user_id not in ADMIN_USER_IDS:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ У вас нет доступа к админским функциям.",
                reply_markup=reply_markup
            )
            return
        
        if len(context.args) < 2:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Укажите ID пользователя и тип плана!\n"
                "Пример: `/add_subscription 123456 basic`",
                reply_markup=reply_markup
            )
            return
        
        try:
            target_user_id = int(context.args[0])
            plan_type = context.args[1].lower()
            
            if plan_type not in self.subscription_manager.get_available_plans():
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await self.update_info_message(
                    update,
                    f"❌ Неизвестный план: {plan_type}",
                    reply_markup=reply_markup
                )
                return
            
            logger.info(f"Adding subscription via admin command for user {target_user_id}: plan={plan_type}")
            success = self.subscription_manager.add_subscription(target_user_id, plan_type)
            logger.info(f"Admin subscription result for user {target_user_id}: {success}")
            
            if success:
                plan = self.subscription_manager.get_available_plans()[plan_type]
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await self.update_info_message(
                    update,
                    f"✅ Подписка успешно добавлена!\n"
                    f"Пользователь: {target_user_id}\n"
                    f"План: {plan['name']}",
                    reply_markup=reply_markup
                )
            else:
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await self.update_info_message(
                    update,
                    "❌ Ошибка при добавлении подписки.",
                    reply_markup=reply_markup
                )
                
        except ValueError:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Неверный ID пользователя.",
                reply_markup=reply_markup
            )
    
    async def test_api_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Тестирование подключения к DeepSeek API"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested API test via command")
        
        if user_id not in ADMIN_USER_IDS:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ У вас нет доступа к админским функциям.",
                reply_markup=reply_markup
            )
            return
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, "🔍 Тестирование подключения к DeepSeek API...", reply_markup=reply_markup)
        
        try:
            success = self.deepseek_api.test_connection()
            if success:
                await self.update_info_message(update, "✅ Подключение к DeepSeek API успешно!", reply_markup=reply_markup)
            else:
                await self.update_info_message(update, "❌ Ошибка подключения к DeepSeek API. Проверьте API ключ.", reply_markup=reply_markup)
        except Exception as e:
            await self.update_info_message(update, f"❌ Ошибка при тестировании API: {str(e)}", reply_markup=reply_markup)
    
    async def voice_settings_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Управление настройками голосовых функций"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested voice settings via command")
        
        if user_id not in ADMIN_USER_IDS:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ У вас нет доступа к админским функциям.",
                reply_markup=reply_markup
            )
            return
        
        # Получаем статус голосовых функций
        voice_status = self.voice_integration.is_available()
        
        settings_message = f"""🎤 **Настройки голосовых функций**

✅ **Распознавание речи:** {'Работает' if voice_status else 'Недоступно'}
✅ **Синтез речи:** {'Работает' if voice_status else 'Недоступно'}
✅ **Голосовые ответы:** {'Включены' if VOICE_RESPONSES_ENABLED else 'Отключены'}
✅ **Максимальная длина ответа:** {MAX_VOICE_RESPONSE_LENGTH} символов

**Доступные команды:**
• `/voice_settings` - Показать эти настройки
• `/test_voice` - Тестировать голосовые функции

**Примечание:** Голосовые ответы отправляются только на голосовые сообщения."""
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, settings_message, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)
    
    
    async def users_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда для управления пользователями (админ)"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested users management via command")
        
        if user_id not in ADMIN_USER_IDS:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ У вас нет доступа к админским функциям.",
                reply_markup=reply_markup
            )
            return
        
        # Показываем статистику пользователей
        await self.admin_users(update, context)
    
    async def command1_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command1 - Профиль"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command1 (Profile)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.show_profile(update, context)
    
    async def command2_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command2 - Сброс контекста"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command2 (Reset context)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.reset_context_inline(update, context)
    
    async def command3_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command3 - Помощь"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command3 (Help)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.show_help_inline(update, context)
    
    async def command4_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command4 - Статус подписки"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command4 (Subscription status)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.show_status_inline(update, context)
    
    async def command5_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command5 - Моя статистика"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command5 (My statistics)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.show_stats_inline(update, context)
    
    async def command6_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command6 - Подписки"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command6 (Subscriptions)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.show_plans_inline(update, context)
    
    async def command7_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command7 - Настройки"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command7 (Settings)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.show_settings(update, context)
    
    async def command8_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /command8 - Обратная связь"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} used command8 (Feedback)")
        
        # Отправляем новое сообщение вместо замены предыдущего
        await self.show_feedback(update, context)
    
    async def handle_voice_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка голосовых сообщений"""
        user_id = update.effective_user.id
        voice = update.message.voice
        
        logger.info(f"🎤 Processing voice message from user {user_id}, duration: {voice.duration if voice else 'unknown'} seconds, file_id: {voice.file_id if voice else 'none'}")
        
        if voice is None:
            await update.message.reply_text("❌ Голосовое сообщение не найдено.")
            return
        
        # Проверяем доступ пользователя к голосовым сообщениям
        try:
            logger.info(f"Starting voice access check for user {user_id}")
            has_access, error_message = self.subscription_manager.check_voice_access(user_id)
            logger.info(f"Voice access check for user {user_id}: has_access={has_access}, error={error_message}")
        except Exception as e:
            logger.error(f"Error checking voice access for user {user_id}: {e}")
            has_access, error_message = False, f"Ошибка проверки доступа: {str(e)}"
        
        if not has_access:
            logger.info(f"User {user_id} denied voice access: {error_message}")
            keyboard = [
                [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                error_message,
                reply_markup=reply_markup
            )
            return
        
        # Отправляем сообщение о том, что бот обрабатывает запрос
        processing_message = await update.message.reply_text("🎤 Обрабатываю голосовое сообщение...")
        
        try:
            # Получаем аудиофайл
            file = await context.bot.get_file(voice.file_id)
            file_content = await file.download_as_bytearray()
            
            # Распознаем речь
            logger.info(f"🎤 Starting speech recognition for user {user_id}, file size: {len(file_content)} bytes")
            success, recognized_text = await self.voice_integration.process_voice_message(file_content)
            logger.info(f"🎤 Speech recognition result for user {user_id}: success={success}, text_length={len(recognized_text) if recognized_text else 0}")
            
            # Удаляем сообщение о обработке
            try:
                await processing_message.delete()
                logger.info(f"🎤 Processing message deleted for user {user_id}")
            except Exception as e:
                logger.error(f"Error deleting processing message for user {user_id}: {e}")
            
            if not success:
                logger.warning(f"🎤 Speech recognition failed for user {user_id}: {recognized_text}")
                await update.message.reply_text(f"❌ {recognized_text}")
                # Даже если распознавание не удалось, увеличиваем счетчик голосовых сообщений
                # так как пользователь отправил голосовое сообщение
                logger.info(f"Incrementing voice usage for failed recognition for user {user_id}")
                self.db.increment_voice_usage(user_id)
                logger.info(f"Voice usage incremented for failed recognition for user {user_id}")
                return
            
            # Увеличиваем счетчик голосовых сообщений
            logger.info(f"Incrementing voice usage for user {user_id}")
            self.db.increment_voice_usage(user_id)
            logger.info(f"Voice usage incremented for user {user_id}")
            
            # Отправляем распознанный текст
            logger.info(f"🎤 Sending recognized text to user {user_id}: {recognized_text[:100]}...")
            await update.message.reply_text(
                f"🎤 **Распознанный текст:**\n{recognized_text}",
                parse_mode=ParseMode.MARKDOWN
            )
            
            # Теперь обрабатываем распознанный текст как обычное сообщение
            # Создаем фейковое обновление с текстом
            class FakeMessage:
                def __init__(self, text):
                    self.text = text
                    self.reply_text = update.message.reply_text
                    self.reply_markup = update.message.reply_markup
            
            fake_update = type('Update', (), {
                'effective_user': update.effective_user,
                'effective_chat': update.effective_chat,
                'message': FakeMessage(recognized_text)
            })()
            
            # Обрабатываем как голосовое сообщение с особым промтом
            logger.info(f"🎤 Processing recognized text as voice message for user {user_id}")
            response_text = await self.handle_voice_message_with_response(fake_update, context)
            logger.info(f"🎤 Got voice response for user {user_id}, length: {len(response_text) if response_text else 0}")
            
            # Если получили ответ, отправляем его голосовым сообщением
            if response_text:
                logger.info(f"🎤 Sending voice response to user {user_id}")
                await self.send_voice_response(update, response_text)
            else:
                logger.warning(f"🎤 No response text received for user {user_id}")
            
        except Exception as e:
            logger.error(f"Error processing voice message for user {user_id}: {e}")
            # Удаляем сообщение о обработке
            try:
                await processing_message.delete()
            except Exception as delete_error:
                logger.error(f"Error deleting processing message for user {user_id}: {delete_error}")
            
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Произошла ошибка при обработке голосового сообщения. Попробуйте позже.",
                reply_markup=reply_markup
            )
    
    async def handle_message_with_response(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
        """Обработка сообщения с возвратом текста ответа"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        logger.info(f"Processing message with response for user {user_id}: {message_text[:50]}...")
        
        # Проверяем длину сообщения
        if len(message_text) > MAX_MESSAGE_LENGTH:
            return f"❌ Сообщение слишком длинное! Максимальная длина: {MAX_MESSAGE_LENGTH} символов."
        
        # Проверяем лимиты запросов
        rate_limit_ok, rate_limit_message = self.rate_limiter.check_rate_limits(user_id)
        if not rate_limit_ok:
            return rate_limit_message
        
        # Проверяем доступ пользователя
        has_access, error_message = self.subscription_manager.check_user_access(user_id)
        
        if not has_access:
            # Если у пользователя нет подписки, предлагаем пробную
            if not self.db.has_used_trial(user_id):
                return f"{error_message}\n\n🎁 У вас есть возможность получить пробную подписку 'Стартовый' на 12 часов! Используйте команду /trial"
            return error_message
        
        try:
            # Проверяем кэш
            cached_response = self.cache_manager.get_cached_response(message_text)
            if cached_response:
                logger.info(f"Cache HIT for user {user_id}")
                # Записываем запрос для лимитов
                self.rate_limiter.record_request(user_id)
                # Увеличиваем счетчик использования
                self.subscription_manager.increment_usage(user_id)
                
                # Сохраняем в историю с пометкой о кэше (только если это не командное сообщение)
                if not self.is_command_message(message_text):
                    self.db.add_message_history(
                        user_id=user_id,
                        message_text=message_text,
                        response_text=cached_response['content'],
                        tokens_used=cached_response['tokens_used']
                    )
                
                return f"{cached_response['content']}\n\n💾 *Ответ из кэша (использован {cached_response['cache_hits']} раз)*"
            
            # Строим контекст диалога из истории
            logger.info(f"Building message history for user {user_id}")
            history = self.db.get_message_history(user_id, limit=10)
            messages = []
            system_prompt = "Вы — дружелюбный и полезный помощник. Отвечайте кратко и по делу."
            messages.append({"role": "system", "content": system_prompt})
            
            # Ограничиваем количество сообщений в контексте
            context_messages = []
            for item in history:
                context_messages.append({"role": "user", "content": item['message_text']})
                if item.get('response_text'):
                    context_messages.append({"role": "assistant", "content": item['response_text']})
            
            # Берем только последние 12 сообщений для контекста
            if len(context_messages) > 12:
                context_messages = context_messages[-12:]
                logger.info(f"Truncated context to last 12 messages for user {user_id}")
            
            messages.extend(context_messages)
            messages.append({"role": "user", "content": message_text})

            logger.info(f"Sending request to DeepSeek API for user {user_id} with {len(messages)} messages")
            # Отправляем запрос к DeepSeek API с контекстом
            response = self.deepseek_api.send_messages(messages)
            
            if response:
                logger.info(f"Got response from API for user {user_id}")
                
                # Записываем запрос для лимитов
                self.rate_limiter.record_request(user_id)
                
                # Увеличиваем счетчик использования
                try:
                    self.subscription_manager.increment_usage(user_id)
                    logger.info(f"Incremented usage for user {user_id}")
                except Exception as e:
                    logger.error(f"Error incrementing usage for user {user_id}: {e}")
                
                # Кэшируем ответ
                self.cache_manager.cache_response(message_text, response['content'], response['tokens_used'])
                
                # Сохраняем в историю (только если это не командное сообщение)
                if not self.is_command_message(message_text):
                    try:
                        self.db.add_message_history(
                            user_id=user_id,
                            message_text=message_text,
                            response_text=response['content'],
                            tokens_used=response['tokens_used']
                        )
                        logger.info(f"Saved message history for user {user_id}")
                    except Exception as e:
                        logger.error(f"Error saving message history for user {user_id}: {e}")
                else:
                    logger.info(f"Skipped saving command message to history for user {user_id}: {message_text}")
                
                return response['content']
            else:
                logger.error(f"No response from API for user {user_id}")
                return "❌ Ошибка при обработке запроса. Попробуйте позже или обратитесь к администратору."
                
        except Exception as e:
            logger.error(f"Error processing message for user {user_id}: {e}")
            return "❌ Произошла ошибка при обработке вашего запроса. Попробуйте позже."
    
    async def handle_voice_message_with_response(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
        """Обработка голосового сообщения с особым промтом для чистого текста"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        logger.info(f"🎤 Processing voice message with response for user {user_id}: {message_text[:50]}...")
        
        # Проверяем длину сообщения
        if len(message_text) > MAX_MESSAGE_LENGTH:
            return f"❌ Сообщение слишком длинное! Максимальная длина: {MAX_MESSAGE_LENGTH} символов."
        
        # Проверяем лимиты запросов
        rate_limit_ok, rate_limit_message = self.rate_limiter.check_rate_limits(user_id)
        if not rate_limit_ok:
            return rate_limit_message
        
        # Проверяем доступ пользователя
        has_access, error_message = self.subscription_manager.check_user_access(user_id)
        
        if not has_access:
            return error_message
        
        try:
            # Получаем историю сообщений
            history = self.db.get_message_history(user_id, limit=10)
            
            # Создаем сообщения для API с особым промтом для голосовых сообщений
            messages = []
            
            # Добавляем системный промт для голосовых сообщений
            voice_system_prompt = """Ты - полезный AI-ассистент. Пользователь отправил голосовое сообщение, и твой ответ будет озвучен.

ВАЖНО: Твой ответ будет преобразован в речь, поэтому:
- НЕ используй знаки препинания (точки, запятые, восклицательные знаки, вопросительные знаки, двоеточия, точки с запятой)
- НЕ используй кавычки, скобки, тире, дефисы
- НЕ используй специальные символы (@, #, $, %, ^, &, *, +, =, |, \, /, <, >, ~, `)
- НЕ используй эмодзи
- Пиши только чистый текст, разделяя предложения пробелами
- Используй простые и понятные слова
- Говори естественно, как в обычной беседе

Отвечай на русском языке, если пользователь пишет на русском."""
            
            messages.append({"role": "system", "content": voice_system_prompt})
            
            # Добавляем историю сообщений
            for msg in history:
                if msg['message_text'] and msg['response_text']:
                    messages.append({"role": "user", "content": msg['message_text']})
                    messages.append({"role": "assistant", "content": msg['response_text']})
            
            # Добавляем текущее сообщение
            messages.append({"role": "user", "content": message_text})
            
            # Отправляем запрос к DeepSeek API
            logger.info(f"🎤 Sending voice request to DeepSeek API for user {user_id} with {len(messages)} messages")
            response = self.deepseek_api.send_messages(messages)
            
            if response:
                # Извлекаем текст из словаря ответа
                response_text = response.get('content', '').strip()
                logger.info(f"🎤 Voice response received for user {user_id}: {response_text[:100]}...")
                
                # Сохраняем в историю
                self.db.add_message_history(user_id, message_text, response_text)
                
                # Увеличиваем счетчик использования
                self.db.increment_usage(user_id)
                
                return response_text
            else:
                logger.error(f"🎤 No response from DeepSeek API for user {user_id}")
                return "❌ Не удалось получить ответ от ИИ. Попробуйте позже."
                
        except Exception as e:
            logger.error(f"🎤 Error processing voice message for user {user_id}: {e}")
            return "❌ Произошла ошибка при обработке вашего запроса. Попробуйте позже."
    
    async def send_voice_response(self, update: Update, response_text: str):
        """Отправляет голосовой ответ"""
        user_id = update.effective_user.id
        logger.info(f"Sending voice response to user {user_id}, text length: {len(response_text)}")
        
        try:
            # Проверяем, включены ли голосовые ответы
            if not VOICE_RESPONSES_ENABLED:
                logger.info(f"Voice responses disabled, sending text response to user {user_id}")
                await update.message.reply_text(
                    f"🎤 **Ответ:**\n{response_text}",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            # Если текст слишком длинный, разбиваем на части
            if len(response_text) > MAX_VOICE_RESPONSE_LENGTH:
                logger.info(f"Text too long ({len(response_text)} chars), splitting into parts")
                
                # Разбиваем текст на предложения
                sentences = response_text.split('. ')
                parts = []
                current_part = ""
                
                for sentence in sentences:
                    if len(current_part + sentence + '. ') <= MAX_VOICE_RESPONSE_LENGTH:
                        current_part += sentence + '. '
                    else:
                        if current_part:
                            parts.append(current_part.strip())
                        current_part = sentence + '. '
                
                if current_part:
                    parts.append(current_part.strip())
                
                # Отправляем первую часть как голосовое сообщение
                if parts:
                    first_part = parts[0]
                    audio_data = await self.voice_integration.text_to_speech(first_part, "ru")
                    
                    if audio_data:
                        await update.message.reply_voice(
                            voice=audio_data,
                            caption=f"🎤 **Голосовой ответ (часть 1 из {len(parts)}):**\n{first_part[:100]}{'...' if len(first_part) > 100 else ''}",
                            parse_mode=ParseMode.MARKDOWN
                        )
                        logger.info(f"Voice response part 1/{len(parts)} sent successfully")
                    else:
                        # Если TTS не работает, отправляем текстовый ответ
                        await update.message.reply_text(
                            f"🎤 **Ответ (часть 1 из {len(parts)}):**\n{first_part}",
                            parse_mode=ParseMode.MARKDOWN
                        )
                        logger.info("Text response part 1 sent (TTS unavailable)")
                    
                    # Отправляем остальные части как текстовые сообщения
                    for i, part in enumerate(parts[1:], 2):
                        await update.message.reply_text(
                            f"🎤 **Ответ (часть {i} из {len(parts)}):**\n{part}",
                            parse_mode=ParseMode.MARKDOWN
                        )
                        logger.info(f"Text response part {i}/{len(parts)} sent")
                
                return
            
            # Генерируем аудио для короткого текста
            audio_data = await self.voice_integration.text_to_speech(response_text, "ru")
            
            if audio_data:
                # Отправляем голосовое сообщение
                await update.message.reply_voice(
                    voice=audio_data,
                    caption=f"🎤 **Голосовой ответ:**\n{response_text[:100]}{'...' if len(response_text) > 100 else ''}",
                    parse_mode=ParseMode.MARKDOWN
                )
                logger.info("Voice response sent successfully")
            else:
                # Если TTS не работает, отправляем текстовый ответ
                await update.message.reply_text(
                    f"🎤 **Ответ:**\n{response_text}",
                    parse_mode=ParseMode.MARKDOWN
                )
                logger.info("Text response sent (TTS unavailable)")
                
        except Exception as e:
            logger.error(f"Error sending voice response: {e}")
            # В случае ошибки отправляем текстовый ответ
            await update.message.reply_text(
                f"🎤 **Ответ:**\n{response_text}",
                parse_mode=ParseMode.MARKDOWN
            )
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка обычных сообщений"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        logger.info(f"Processing message from user {user_id}: {message_text[:50]}...")
        
        # Все команды теперь обрабатываются через CommandHandler (/command1, /command2, etc.)
        
        # Проверяем длину сообщения
        if len(message_text) > MAX_MESSAGE_LENGTH:
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                f"❌ Сообщение слишком длинное! Максимальная длина: {MAX_MESSAGE_LENGTH} символов.",
                reply_markup=reply_markup
            )
            return
        
        # Проверяем доступ пользователя
        has_access, error_message = self.subscription_manager.check_user_access(user_id)
        
        if not has_access:
            keyboard = [
                [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                error_message,
                reply_markup=reply_markup
            )
            return
        
        # Отправляем сообщение о том, что бот обрабатывает запрос
        processing_message = await update.message.reply_text("🤔 Обрабатываю ваш запрос...")
        
        try:
            # Строим контекст диалога из истории
            logger.info(f"Building message history for user {user_id}")
            history = self.db.get_message_history(user_id, limit=10)  # Уменьшаем лимит с 20 до 10
            messages = []
            system_prompt = "Вы — дружелюбный и полезный помощник. Отвечайте кратко и по делу."
            messages.append({"role": "system", "content": system_prompt})
            
            # Ограничиваем количество сообщений в контексте (максимум 6 пар сообщений)
            context_messages = []
            for item in history:
                context_messages.append({"role": "user", "content": item['message_text']})
                if item.get('response_text'):
                    context_messages.append({"role": "assistant", "content": item['response_text']})
            
            # Берем только последние 12 сообщений (6 пар) для контекста
            if len(context_messages) > 12:
                context_messages = context_messages[-12:]
                logger.info(f"Truncated context to last 12 messages for user {user_id}")
            
            messages.extend(context_messages)
            messages.append({"role": "user", "content": message_text})

            logger.info(f"Sending request to DeepSeek API for user {user_id} with {len(messages)} messages")
            # Отправляем запрос к DeepSeek API с контекстом
            response = self.deepseek_api.send_messages(messages)
            
            if response:
                logger.info(f"Got response from API for user {user_id}")
                # Увеличиваем счетчик использования
                try:
                    self.subscription_manager.increment_usage(user_id)
                    logger.info(f"Incremented usage for user {user_id}")
                except Exception as e:
                    logger.error(f"Error incrementing usage for user {user_id}: {e}")
                
                # Сохраняем в историю (только если это не командное сообщение)
                if not self.is_command_message(message_text):
                    try:
                        self.db.add_message_history(
                            user_id=user_id,
                            message_text=message_text,
                            response_text=response['content'],
                            tokens_used=response['tokens_used']
                        )
                        logger.info(f"Saved message history for user {user_id}")
                    except Exception as e:
                        logger.error(f"Error saving message history for user {user_id}: {e}")
                else:
                    logger.info(f"Skipped saving command message to history for user {user_id}: {message_text}")
                
                # Удаляем сообщение о обработке
                try:
                    await processing_message.delete()
                except Exception as e:
                    logger.error(f"Error deleting processing message for user {user_id}: {e}")
                
                # Отправляем ответ как обычное сообщение (не в информационное окно)
                await update.message.reply_text(
                    response['content'],
                    parse_mode=ParseMode.MARKDOWN
                )
                logger.info(f"Sent response to user {user_id}")
            else:
                logger.error(f"No response from API for user {user_id}")
                # Удаляем сообщение о обработке
                try:
                    await processing_message.delete()
                except Exception as e:
                    logger.error(f"Error deleting processing message for user {user_id}: {e}")
                
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await self.update_info_message(
                    update,
                    "❌ Ошибка при обработке запроса. Попробуйте позже или обратитесь к администратору.",
                    reply_markup=reply_markup
                )
                
        except Exception as e:
            logger.error(f"Error processing message for user {user_id}: {e}")
            # Удаляем сообщение о обработке
            try:
                await processing_message.delete()
            except Exception as delete_error:
                logger.error(f"Error deleting processing message for user {user_id}: {delete_error}")
            
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ Произошла ошибка при обработке вашего запроса. Попробуйте позже.",
                reply_markup=reply_markup
            )
    
    async def show_help_inline(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать справку в inline режиме"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested help")
        
        help_text = """📚 Справка по использованию бота

Основные команды:
• /start — Запуск бота
• /help — Эта справка
• /trial — Пробная подписка (12 часов бесплатно!)
• /plans — Просмотр планов подписки
• /subscribe <код_плана> — Покупка подписки
• /status — Информация о вашей подписке
• /stats — Ваша статистика использования
• /reset — Сбросить контекст

Как использовать:
1. Получите пробную подписку: /trial
2. Или купите подписку: /subscribe starter
3. Отправляйте любые сообщения боту
4. Получайте ответы от ИИ DeepSeek

💾 **Кэширование:**
• Повторные вопросы получают мгновенные ответы из кэша
• Это экономит время и снижает затраты на API

Примеры использования:
• Напиши стихотворение о весне
• Объясни квантовую физику простыми словами
• Помоги решить математическую задачу
• Напиши код на Python для парсинга сайта

Ограничения:
• Максимальная длина сообщения: 4000 символов
• Лимиты зависят от выбранного плана подписки
• Лимиты по времени: запросы в минуту/час

Поддержка:
Если у вас возникли вопросы, обратитесь к администратору."""
        
        keyboard = [
            [InlineKeyboardButton("♻️ Сбросить контекст", callback_data="reset_context")],
            [InlineKeyboardButton("🔙 Назад к помощи", callback_data="menu_help")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, help_text, reply_markup=reply_markup)
    
    async def show_status_inline(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать статус в inline режиме"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested status")
        logger.info(f"Getting inline status for user {user_id}")
        status_message = self.subscription_manager.format_limits_message(user_id)
        logger.info(f"Inline status message for user {user_id}: {status_message}")
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к статусу", callback_data="menu_status")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, status_message, reply_markup=reply_markup)
    
    async def show_plans_inline(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать планы в inline режиме"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested plans")
        plans_message = self.subscription_manager.format_subscription_plans()
        
        keyboard = [
            [InlineKeyboardButton("🔹 Стартовый", callback_data="subscribe_starter")],
            [InlineKeyboardButton("🔹 Оптимальный", callback_data="subscribe_optimal")],
            [InlineKeyboardButton("🔹 Суперплан", callback_data="subscribe_superplan")],
            [InlineKeyboardButton("🔙 Назад к подпискам", callback_data="menu_subscriptions")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, plans_message, reply_markup=reply_markup)
    
    async def show_stats_inline(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать статистику в inline режиме"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested stats")
        stats = self.db.get_user_stats(user_id)
        
        # Проверяем, является ли пользователь администратором
        is_admin = user_id in ADMIN_USER_IDS
        
        if is_admin:
            stats_message = f"""
🔧 **Статистика администратора**

💬 **Всего сообщений:** {stats['total_messages']}
🔤 **Всего токенов:** {stats['total_tokens']}
📈 **Сегодня:** {stats['today_usage']} сообщений
📊 **Этот месяц:** {stats['monthly_usage']} сообщений

🎯 **Статус:** Администратор (безлимитный доступ)
💡 **Примечание:** У вас есть полный доступ к боту без ограничений
            """
        else:
            stats_message = f"""
📊 **Ваша статистика**

💬 **Всего сообщений:** {stats['total_messages']}
🔤 **Всего токенов:** {stats['total_tokens']}
📈 **Сегодня:** {stats['today_usage']} сообщений
📊 **Этот месяц:** {stats['monthly_usage']} сообщений

Используйте `/status` для информации о лимитах подписки.
            """
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к статусу", callback_data="menu_status")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, stats_message, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)
    
    async def reset_context_inline(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Сбросить контекст в inline режиме"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested context reset")
        
        try:
            # Очищаем историю сообщений
            self.db.clear_message_history(user_id)
            logger.info(f"Reset context for user {user_id}")
            
            keyboard = [
                [InlineKeyboardButton("🔙 Назад к настройкам", callback_data="menu_settings")],
                [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.send_info_message(
                update,
                "♻️ Контекст диалога сброшен! Теперь бот будет отвечать без учета предыдущих сообщений.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"Error resetting context for user {user_id}: {e}")
            await self.send_info_message(
                update,
                "❌ Ошибка при сбросе контекста. Попробуйте позже.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]])
            )
    
    async def show_admin_inline(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать админскую панель в inline режиме"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested admin panel")
        
        if user_id not in ADMIN_USER_IDS:
            logger.warning(f"User {user_id} attempted to access admin panel without permission")
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await self.update_info_message(
                update,
                "❌ У вас нет доступа к админским функциям.",
                reply_markup=reply_markup
            )
            return
        
        admin_message = """
🔧 **Админская панель**

**Доступные команды:**
• `/add_subscription <user_id> <plan_type>` - Добавить подписку пользователю
• `/test_api` - Тестировать подключение к DeepSeek API
• `/voice_settings` - Настройки голосовых функций

**Статистика:**
• Всего пользователей: [будет добавлено]
• Активных подписок: [будет добавлено]
        """
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к админке", callback_data="menu_admin")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, admin_message, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)
    
    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка callback запросов от inline кнопок"""
        query = update.callback_query
        await query.answer()
        
        user_id = update.effective_user.id
        data = query.data
        
        logger.info(f"User {user_id} clicked callback: {data}")
        
        if data == "show_plans":
            plans_message = self.subscription_manager.format_subscription_plans()
            keyboard = [
                [InlineKeyboardButton("🔹 Стартовый", callback_data="subscribe_starter")],
                [InlineKeyboardButton("🔹 Оптимальный", callback_data="subscribe_optimal")],
                [InlineKeyboardButton("🔹 Суперплан", callback_data="subscribe_superplan")],
                [InlineKeyboardButton("🔙 Назад к подпискам", callback_data="menu_subscriptions")],
                [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(
                plans_message,
                reply_markup=reply_markup
            )
        
        elif data == "show_status":
            logger.info(f"User {user_id} requested status via callback")
            logger.info(f"Getting callback status for user {user_id}")
            status_message = self.subscription_manager.format_limits_message(user_id)
            logger.info(f"Callback status message for user {user_id}: {status_message}")
            keyboard = [
                [InlineKeyboardButton("🔙 Назад к статусу", callback_data="menu_status")],
                [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(status_message, reply_markup=reply_markup)
        
        elif data == "show_stats":
            await self.show_stats_inline(update, context)
        
        elif data == "show_help":
            help_text = """📚 Справка по использованию бота

Основные команды:
• /start — Запуск бота
• /help — Эта справка
• /trial — Пробная подписка (12 часов бесплатно!)
• /plans — Просмотр планов подписки
• /subscribe <код_плана> — Покупка подписки
• /status — Информация о вашей подписке
• /stats — Ваша статистика использования
• /reset — Сбросить контекст

Как использовать:
1. Получите пробную подписку: /trial
2. Или купите подписку: /subscribe starter
3. Отправляйте любые сообщения боту
4. Получайте ответы от ИИ DeepSeek

💾 **Кэширование:**
• Повторные вопросы получают мгновенные ответы из кэша
• Это экономит время и снижает затраты на API

Поддержка:
Если у вас возникли вопросы, обратитесь к администратору."""
            keyboard = [
                [InlineKeyboardButton("♻️ Сбросить контекст", callback_data="reset_context")],
                [InlineKeyboardButton("🔙 Назад к помощи", callback_data="menu_help")],
                [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(help_text, reply_markup=reply_markup)
        
        elif data.startswith("subscribe_"):
            plan_code = data.replace("subscribe_", "")
            
            if plan_code not in self.subscription_manager.get_available_plans():
                await query.edit_message_text("❌ Неизвестный план подписки.")
                return
            
            # Здесь должна быть интеграция с платежной системой
            # Пока что просто добавляем подписку
            logger.info(f"Adding subscription for user {user_id}: plan={plan_code}")
            success = self.subscription_manager.add_subscription(user_id, plan_code)
            logger.info(f"Subscription result for user {user_id}: {success}")
            
            if success:
                plan = self.subscription_manager.get_available_plans()[plan_code]
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await query.edit_message_text(
                    f"✅ **Подписка успешно оформлена!**\n\n"
                    f"🎯 План: {plan['name']}\n"
                    f"📅 Длительность: 30 дней\n"
                    f"📝 {plan['description']}\n\n"
                    f"Теперь вы можете использовать бота! Отправьте любое сообщение.",
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=reply_markup
                )
            else:
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await query.edit_message_text(
                    "❌ Ошибка при оформлении подписки. Попробуйте позже или обратитесь к администратору.",
                    reply_markup=reply_markup
                )
        
        elif data == "reset_context":
            self.db.clear_message_history(user_id)
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text("♻️ Контекст диалога сброшен.", reply_markup=reply_markup)
        
        elif data == "get_trial":
            logger.info(f"User {user_id} requested trial subscription")
            
            # Проверяем, не использовал ли пользователь уже пробную подписку
            if self.db.has_used_trial(user_id):
                logger.info(f"User {user_id} has already used trial subscription")
                keyboard = [
                    [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await query.edit_message_text(
                    "❌ Вы уже использовали пробную подписку.\n\n"
                    "Выберите один из доступных планов подписки для продолжения использования бота.",
                    reply_markup=reply_markup
                )
                return
            
            # Проверяем, есть ли у пользователя активная подписка
            subscription = self.db.get_active_subscription(user_id)
            if subscription:
                logger.info(f"User {user_id} already has active subscription")
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await query.edit_message_text(
                    "✅ У вас уже есть активная подписка!\n\n"
                    "Используйте /status для просмотра информации о вашей подписке.",
                    reply_markup=reply_markup
                )
                return
            
            # Добавляем пробную подписку
            logger.info(f"Attempting to add trial subscription for user {user_id}")
            success = self.subscription_manager.add_trial_subscription(user_id)
            logger.info(f"Trial subscription callback result for user {user_id}: {success}")
            
            if success:
                logger.info(f"Successfully activated trial subscription for user {user_id}")
                keyboard = [
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await query.edit_message_text(
                    "🎉 **Пробная подписка активирована!**\n\n"
                    "🎯 План: Стартовый (пробный)\n"
                    "⏰ Длительность: 12 часов\n"
                    "📊 Лимиты: 15 запросов в сутки, 300 в месяц\n\n"
                    "Теперь вы можете использовать бота! Отправьте любое сообщение.",
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=reply_markup
                )
            else:
                logger.error(f"Failed to activate trial subscription for user {user_id}")
                keyboard = [
                    [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
                    [InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await query.edit_message_text(
                    "❌ Ошибка при активации пробной подписки. Попробуйте позже или обратитесь к администратору.",
                    reply_markup=reply_markup
                )

        # Обработка новых callback'ов для системы меню
        elif data == "menu_help":
            await self.show_menu_help(update, context)
        
        elif data == "menu_subscriptions":
            await self.show_menu_subscriptions(update, context)
        
        elif data == "menu_status":
            await self.show_menu_status(update, context)
        
        elif data == "menu_settings":
            await self.show_menu_settings(update, context)
        
        elif data == "menu_admin":
            await self.show_menu_admin(update, context)
        
        elif data == "show_examples":
            await self.show_examples(update, context)
        
        elif data == "show_limits":
            await self.show_limits(update, context)
        
        elif data == "clear_history":
            await self.clear_history(update, context)
        
        elif data == "back_to_main_menu":
            await self.show_main_menu(update, context)
        
        elif data == "close_menu":
            # Закрываем меню, удаляя сообщение
            try:
                await query.message.delete()
                # Удаляем ссылку на сообщение
                logger.info(f"Menu closed for user {user_id}")
            except Exception as e:
                logger.error(f"Error closing menu for user {user_id}: {e}")
        
        elif data == "admin_users":
            await self.admin_users(update, context)
        
        elif data == "admin_stats":
            await self.admin_stats(update, context)

        elif data == "back_to_start":
            # Возвращаемся к главному меню
            await self.show_main_menu(update, context)
    
    def run(self):
        """Запуск бота"""
        logger.info("Starting DeepSeek Bot...")
        
        # Запускаем бота с периодической очисткой
        self.application.run_polling()
        logger.info("DeepSeek Bot started successfully")
    
    async def start_periodic_cleanup(self, application):
        """Запускает периодическую очистку старых сообщений"""
        logger.info("Starting periodic cleanup task")
        asyncio.create_task(self.periodic_cleanup())

    async def show_profile(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать профиль пользователя"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested profile")
        
        # Получаем информацию о пользователе
        user_stats = self.db.get_user_stats(user_id)
        subscription = self.db.get_active_subscription(user_id)
        
        # Проверяем, является ли пользователь администратором
        is_admin = user_id in ADMIN_USER_IDS
        
        if is_admin:
            profile_text = f"""👤 **Ваш профиль**
            
🔧 **Статус:** Администратор
🎯 **Доступ:** Безлимитный (полный доступ к ИИ)

📊 **Статистика использования:**
• Всего сообщений: {user_stats['total_messages']}
• Всего токенов: {user_stats['total_tokens']:,}
• Сегодня: {user_stats['today_usage']} сообщений
• Этот месяц: {user_stats['monthly_usage']} сообщений

💡 **Примечание:** У вас есть полный доступ к боту без ограничений"""
        else:
            if subscription:
                plan_name = subscription.get('plan_name', 'Неизвестный план')
                expires_at = subscription.get('expires_at', 'Неизвестно')
                profile_text = f"""👤 **Ваш профиль**
                
✅ **Подписка активна**
🎯 **План:** {plan_name}
📅 **Действует до:** {expires_at}

📊 **Статистика использования:**
• Всего сообщений: {user_stats['total_messages']}
• Всего токенов: {user_stats['total_tokens']:,}
• Сегодня: {user_stats['today_usage']} сообщений
• Этот месяц: {user_stats['monthly_usage']} сообщений"""
            else:
                profile_text = f"""👤 **Ваш профиль**
                
❌ **Подписка неактивна**
🎁 **Пробная подписка:** {'Использована' if self.db.has_used_trial(user_id) else 'Доступна'}

📊 **Статистика использования:**
• Всего сообщений: {user_stats['total_messages']}
• Всего токенов: {user_stats['total_tokens']:,}
• Сегодня: {user_stats['today_usage']} сообщений
• Этот месяц: {user_stats['monthly_usage']} сообщений

💡 **Для продолжения работы получите подписку**"""
        
        keyboard = [
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, profile_text, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)

    async def show_settings(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать настройки бота"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested settings")
        
        settings_text = """⚙️ **Настройки бота**

🔧 **Доступные настройки:**

**🎤 Голосовые функции:**
• Распознавание речи: Включено
• Синтез речи: Включено
• Голосовые ответы: Включено

**💾 Кэширование:**
• Автоматическое кэширование: Включено
• Очистка старых данных: Автоматически

**🔔 Уведомления:**
• Уведомления о новых функциях: Включено
• Уведомления об обновлениях: Включено

**🌐 Язык интерфейса:**
• Русский (по умолчанию)

💡 **Примечание:** Большинство настроек управляются администратором. Для изменения настроек обратитесь к администратору."""
        
        keyboard = [
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, settings_text, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)

    async def show_feedback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать форму обратной связи"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested feedback")
        
        feedback_text = """📝 **Обратная связь**

Мы ценим ваше мнение и готовы выслушать ваши предложения!

**📧 Способы связи:**

**💬 Через бота:**
• Отправьте сообщение с пометкой "Обратная связь:"
• Опишите вашу проблему или предложение
• Мы обязательно рассмотрим ваше сообщение

**📋 Типы обращений:**
• 🐛 Сообщения об ошибках
• 💡 Предложения по улучшению
• ❓ Вопросы по использованию
• 🔧 Технические проблемы

**⏱️ Время ответа:**
• Обычно в течение 24 часов
• В выходные дни может быть дольше

**📝 Пример сообщения:**
```
Обратная связь: При использовании команды /img бот не отвечает. Прошу исправить.
```

Спасибо за использование нашего бота! 🙏"""
        
        keyboard = [
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.send_info_message(update, feedback_text, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)

    async def show_main_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать главное меню с командами в списке"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} opened main menu")
        
        # Проверяем, является ли пользователь администратором
        is_admin = user_id in ADMIN_USER_IDS
        
        if is_admin:
            welcome_message = f"""
🤖 **Главное меню DeepSeek Bot**

Привет! 👋

🔧 **Статус:** Администратор
🎯 **Доступ:** Безлимитный (полный доступ к ИИ)

**Доступные команды:**
            """
        else:
            welcome_message = f"""
🤖 **Главное меню DeepSeek Bot**

Привет! 👋

**Доступные команды:**
            """
        
        # Создаем список команд (как на второй картинке)
        commands_text = """
• `Профиль` - информация о профиле
• `Сброс контекста` - очистить историю диалога
• `Помощь` - справка по использованию
• `Статус подписки` - информация о подписке
• `Моя статистика` - статистика использования
• `Подписки` - планы и покупка подписки
• `Настройки` - настройки бота
• `Обратная связь` - связаться с поддержкой
        """
        
        if is_admin:
            commands_text += """
• `/admin` - админская панель
• `/users` - управление пользователями
            """
        
        welcome_message += commands_text
        
        # Кнопка для закрытия меню
        keyboard = [
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, welcome_message, reply_markup=reply_markup)

    async def show_menu_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать подменю помощи"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} opened help submenu")
        
        help_text = """📚 **Раздел помощи и справки**

Выберите интересующий вас раздел:"""
        
        keyboard = [
            [InlineKeyboardButton("📖 Основная справка", callback_data="show_help")],
            [InlineKeyboardButton("💡 Примеры использования", callback_data="show_examples")],
            [InlineKeyboardButton("🚫 Ограничения и лимиты", callback_data="show_limits")],
            [InlineKeyboardButton("🔙 Назад в главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, help_text, reply_markup=reply_markup)

    async def show_menu_subscriptions(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать подменю подписок"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} opened subscriptions submenu")
        
        sub_text = """💳 **Раздел планов и подписок**

Выберите интересующий вас раздел:"""
        
        keyboard = [
            [InlineKeyboardButton("🎁 Пробная подписка", callback_data="get_trial")],
            [InlineKeyboardButton("💳 Планы подписки", callback_data="show_plans")],
            [InlineKeyboardButton("📋 Моя подписка", callback_data="show_status")],
            [InlineKeyboardButton("🔙 Назад в главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, sub_text, reply_markup=reply_markup)

    async def show_menu_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать подменю статуса"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} opened status submenu")
        
        status_text = """📊 **Раздел статуса и статистики**

Выберите интересующий вас раздел:"""
        
        keyboard = [
            [InlineKeyboardButton("📊 Текущий статус", callback_data="show_status")],
            [InlineKeyboardButton("📈 Моя статистика", callback_data="show_stats")],
            [InlineKeyboardButton("🔙 Назад в главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, status_text, reply_markup=reply_markup)

    async def show_menu_settings(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать подменю настроек"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} opened settings submenu")
        
        settings_text = """⚙️ **Раздел настроек и управления**

Выберите интересующий вас раздел:"""
        
        keyboard = [
            [InlineKeyboardButton("♻️ Сбросить контекст", callback_data="reset_context")],
            [InlineKeyboardButton("🗑️ Очистить историю", callback_data="clear_history")],
            [InlineKeyboardButton("🔙 Назад в главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, settings_text, reply_markup=reply_markup)

    async def show_menu_admin(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать подменю администратора"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} opened admin submenu")
        
        admin_text = """🔧 **Админская панель**

Выберите действие:"""
        
        keyboard = [
            [InlineKeyboardButton("👥 Управление пользователями", callback_data="admin_users")],
            [InlineKeyboardButton("📊 Общая статистика", callback_data="admin_stats")],
            [InlineKeyboardButton("🔙 Назад в главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, admin_text, reply_markup=reply_markup)

    async def show_examples(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать примеры использования"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested examples")
        
        examples_text = """💡 **Примеры использования бота**

**🎨 Творческие задачи:**
• Напиши стихотворение о весне
• Создай рассказ о космическом путешествии
• Придумай сценарий для короткого фильма

**📚 Обучение:**
• Объясни квантовую физику простыми словами
• Помоги решить математическую задачу
• Расскажи об истории Древнего Рима

**💻 Программирование:**
• Напиши код на Python для парсинга сайта
• Создай простую игру на JavaScript
• Помоги отладить код

**📝 Работа с текстом:**
• Перефразируй текст
• Исправь грамматические ошибки
• Сократи текст до 100 слов

**🔍 Анализ:**
• Проанализируй преимущества и недостатки
• Сравни две технологии
• Дай рекомендации по улучшению"""
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к помощи", callback_data="menu_help")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, examples_text, reply_markup=reply_markup)

    async def show_limits(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать ограничения и лимиты"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested limits info")
        
        limits_text = """🚫 **Ограничения и лимиты**

**📏 Длина сообщений:**
• Максимальная длина: 4000 символов
• Рекомендуемая длина: до 2000 символов

**⏱️ Временные лимиты:**
• Запросы в минуту: зависит от плана
• Запросы в час: зависит от плана
• Запросы в день: зависит от плана

**💾 Кэширование:**
• Повторные вопросы: мгновенный ответ
• Экономия времени и снижение затрат
• Автоматическая очистка старых данных

**🔒 Безопасность:**
• Запрещены вредоносные запросы
• Модерация контента
• Соблюдение правил использования

**📱 Технические ограничения:**
• Поддержка текстовых сообщений
• Голосовые сообщения (если включены)
• Файлы не поддерживаются"""
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к помощи", callback_data="menu_help")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, limits_text, reply_markup=reply_markup)

    async def clear_history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Очистить историю сообщений пользователя"""
        user_id = update.effective_user.id
        logger.info(f"User {user_id} requested to clear history")
        
        try:
            # Очищаем историю сообщений
            self.db.clear_message_history(user_id)
            # Очищаем кэш
            self.cache_manager.clear_user_cache(user_id)
            
            success_text = """✅ **История успешно очищена!**

🗑️ Удалено:
• История сообщений
• Кэш ответов
• Временные данные

🔄 Контекст сброшен, бот готов к новому диалогу."""
            
        except Exception as e:
            logger.error(f"Error clearing history for user {user_id}: {e}")
            success_text = """❌ **Ошибка при очистке истории**

Попробуйте позже или обратитесь к администратору."""
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к настройкам", callback_data="menu_settings")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, success_text, reply_markup=reply_markup)

    async def admin_users(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать управление пользователями для администратора"""
        user_id = update.effective_user.id
        logger.info(f"Admin {user_id} requested user management")
        
        # Проверяем права администратора
        if user_id not in ADMIN_USER_IDS:
            await self.update_info_message(update, "❌ У вас нет прав для доступа к этой функции.")
            return
        
        try:
            # Получаем статистику пользователей
            total_users = self.db.get_total_users_count()
            active_users = self.db.get_active_users_count()
            trial_users = self.db.get_trial_users_count()
            
            admin_text = f"""👥 **Управление пользователями**

📊 **Статистика:**
• Всего пользователей: {total_users}
• Активных подписок: {active_users}
• Пробных подписок: {trial_users}

🔧 **Действия:**
• Просмотр списка пользователей
• Управление подписками
• Блокировка/разблокировка"""
            
        except Exception as e:
            logger.error(f"Error getting admin users info: {e}")
            admin_text = "❌ Ошибка при получении информации о пользователях"
        
        keyboard = [
            [InlineKeyboardButton("📋 Список пользователей", callback_data="admin_user_list")],
            [InlineKeyboardButton("🔙 Назад к админке", callback_data="menu_admin")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, admin_text, reply_markup=reply_markup)

    async def admin_stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать общую статистику для администратора"""
        user_id = update.effective_user.id
        logger.info(f"Admin {user_id} requested general stats")
        
        # Проверяем права администратора
        if user_id not in ADMIN_USER_IDS:
            await self.update_info_message(update, "❌ У вас нет прав для доступа к этой функции.")
            return
        
        try:
            # Получаем общую статистику
            total_messages = self.db.get_total_messages_count()
            total_tokens = self.db.get_total_tokens_count()
            cache_stats = self.cache_manager.get_cache_stats()
            
            stats_text = f"""📊 **Общая статистика бота**

💬 **Сообщения:**
• Всего сообщений: {total_messages}
• Всего токенов: {total_tokens:,}

💾 **Кэш:**
• Записей в кэше: {cache_stats['total_entries']}
• Общее использование: {cache_stats['total_hits']}
• Среднее использование: {cache_stats['average_hits_per_entry']}

⚙️ **Система:**
• Кэширование: {'Включено' if cache_stats['cache_enabled'] else 'Отключено'}
• Статус: Работает"""
            
        except Exception as e:
            logger.error(f"Error getting admin stats: {e}")
            stats_text = "❌ Ошибка при получении статистики"
        
        keyboard = [
            [InlineKeyboardButton("🔙 Назад к админке", callback_data="menu_admin")],
            [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main_menu")],
            [InlineKeyboardButton("🔙 Закрыть меню", callback_data="close_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.update_info_message(update, stats_text, reply_markup=reply_markup)

if __name__ == "__main__":
    bot = DeepSeekBot()
    bot.run()
