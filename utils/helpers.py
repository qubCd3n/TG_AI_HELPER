# -*- coding: utf-8 -*-
"""
Модуль с вспомогательными функциями бота
"""

try:
    from config import ENABLE_LOGGING, ADMIN_USER_IDS
except ImportError:
    ENABLE_LOGGING = True
    ADMIN_USER_IDS = []
import logging

# Настройка логирования
if ENABLE_LOGGING:
    logger = logging.getLogger(__name__)
else:
    logger = logging.getLogger(__name__)
    logger.disabled = True


class BotHelpers:
    """Класс с вспомогательными функциями бота"""
    
    def __init__(self):
        self.logger = logger
        
        # Список командных сообщений, которые не должны сохраняться в БД
        self.command_messages = [
            "🔙 Назад", "🔙 Закрыть меню",
            "Профиль", "Сброс контекста", "Помощь", 
            "Статус подписки", "Моя статистика", "Подписки",
            "Настройки", "Обратная связь"
        ]
    
    def is_command_message(self, message_text: str) -> bool:
        """Проверяет, является ли сообщение командным (не должно сохраняться в БД)"""
        return message_text in self.command_messages
    
    def is_admin(self, user_id: int) -> bool:
        """Проверяет, является ли пользователь администратором"""
        return user_id in ADMIN_USER_IDS
    
    def format_user_info(self, user) -> str:
        """Форматирует информацию о пользователе"""
        return f"ID: {user.id}, Имя: {user.first_name}, Username: @{user.username or 'N/A'}"
    
    def format_subscription_info(self, subscription_data) -> str:
        """Форматирует информацию о подписке"""
        if not subscription_data:
            return "❌ Подписка не найдена"
        
        plan_name = subscription_data.get('plan_name', 'Неизвестно')
        status = subscription_data.get('status', 'Неизвестно')
        expires_at = subscription_data.get('expires_at', 'Неизвестно')
        requests_used = subscription_data.get('requests_used', 0)
        requests_limit = subscription_data.get('requests_limit', 0)
        
        return f"""
📊 **Информация о подписке:**
• План: {plan_name}
• Статус: {status}
• Истекает: {expires_at}
• Использовано запросов: {requests_used}/{requests_limit}
        """
    
    def format_usage_stats(self, stats) -> str:
        """Форматирует статистику использования"""
        if not stats:
            return "❌ Статистика не найдена"
        
        total_requests = stats.get('total_requests', 0)
        voice_requests = stats.get('voice_requests', 0)
        text_requests = stats.get('text_requests', 0)
        cache_hits = stats.get('cache_hits', 0)
        
        return f"""
📈 **Ваша статистика:**
• Всего запросов: {total_requests}
• Текстовых: {text_requests}
• Голосовых: {voice_requests}
• Из кэша: {cache_hits}
        """
    
    def clean_message_text(self, text: str) -> str:
        """Очищает текст сообщения от лишних символов"""
        if not text:
            return ""
        
        # Убираем лишние пробелы
        text = text.strip()
        
        # Ограничиваем длину
        if len(text) > 4000:
            text = text[:4000] + "..."
        
        return text
    
    def validate_message_length(self, text: str, max_length: int = 4000) -> tuple[bool, str]:
        """Проверяет длину сообщения"""
        if not text:
            return False, "Сообщение пустое"
        
        if len(text) > max_length:
            return False, f"Сообщение слишком длинное (максимум {max_length} символов)"
        
        return True, "OK"
    
    def extract_command_args(self, text: str) -> tuple[str, str]:
        """Извлекает команду и аргументы из текста"""
        if not text or not text.startswith('/'):
            return "", text
        
        parts = text.split(' ', 1)
        command = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        
        return command, args
    
    def format_error_message(self, error: Exception) -> str:
        """Форматирует сообщение об ошибке"""
        error_type = type(error).__name__
        error_message = str(error)
        
        return f"❌ Ошибка ({error_type}): {error_message}"
    
    def format_success_message(self, message: str) -> str:
        """Форматирует сообщение об успехе"""
        return f"✅ {message}"
    
    def format_info_message(self, message: str) -> str:
        """Форматирует информационное сообщение"""
        return f"ℹ️ {message}"
    
    def format_warning_message(self, message: str) -> str:
        """Форматирует предупреждение"""
        return f"⚠️ {message}"
    
    def get_user_mention(self, user) -> str:
        """Получает упоминание пользователя"""
        if user.username:
            return f"@{user.username}"
        elif user.first_name:
            return user.first_name
        else:
            return f"User {user.id}"
    
    def format_timestamp(self, timestamp) -> str:
        """Форматирует временную метку"""
        if not timestamp:
            return "Неизвестно"
        
        try:
            return timestamp.strftime("%d.%m.%Y %H:%M:%S")
        except:
            return str(timestamp)
    
    def truncate_text(self, text: str, max_length: int = 100) -> str:
        """Обрезает текст до указанной длины"""
        if not text:
            return ""
        
        if len(text) <= max_length:
            return text
        
        return text[:max_length-3] + "..."
    
    def is_valid_user_id(self, user_id) -> bool:
        """Проверяет валидность ID пользователя"""
        try:
            return isinstance(user_id, int) and user_id > 0
        except:
            return False
    
    def safe_int(self, value, default: int = 0) -> int:
        """Безопасно преобразует значение в int"""
        try:
            return int(value)
        except (ValueError, TypeError):
            return default
    
    def safe_str(self, value, default: str = "") -> str:
        """Безопасно преобразует значение в str"""
        try:
            return str(value) if value is not None else default
        except:
            return default
