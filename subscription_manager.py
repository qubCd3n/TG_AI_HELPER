import datetime
import logging
from typing import Optional, Dict, Tuple
from database import Database
from config import SUBSCRIPTION_PLANS, ADMIN_USER_IDS, TRIAL_SUBSCRIPTION_ENABLED, TRIAL_SUBSCRIPTION_DURATION_HOURS, TRIAL_SUBSCRIPTION_PLAN

class SubscriptionManager:
    def __init__(self, database: Database):
        import logging
        self.db = database
        self.plans = SUBSCRIPTION_PLANS
        self.admin_user_ids = ADMIN_USER_IDS
        logging.info(f"Initialized SubscriptionManager with {len(self.plans)} plans and {len(self.admin_user_ids)} admin users")
    
    def check_user_access(self, user_id: int) -> Tuple[bool, str]:
        """
        Проверка доступа пользователя к боту
        
        Returns:
            Tuple[bool, str]: (доступ разрешен, сообщение об ошибке)
        """
        
        # Проверяем, является ли пользователь администратором
        if user_id in self.admin_user_ids:
            logging.info(f"User {user_id} has admin access")
            return True, ""
        
        # Проверяем активную подписку
        subscription = self.db.get_active_subscription(user_id)
        
        if not subscription:
            logging.info(f"User {user_id} has no active subscription")
            return False, "У вас нет активной подписки. Используйте /subscribe для покупки подписки."
        
        # Проверяем лимиты
        plan_type = subscription['plan_type']
        plan = self.plans.get(plan_type)
        
        if not plan:
            logging.error(f"User {user_id} has unknown plan type: {plan_type}")
            return False, "Неизвестный тип подписки. Обратитесь к администратору."
        
        # Проверяем дневной лимит
        if plan['daily_limit'] != -1:  # Если не безлимитный
            today_usage = self.db.get_today_usage(user_id)
            if today_usage >= plan['daily_limit']:
                logging.info(f"User {user_id} reached daily limit: {today_usage}/{plan['daily_limit']}")
                return False, f"Достигнут дневной лимит ({plan['daily_limit']} сообщений). Лимит обновится завтра."
        
        # Проверяем месячный лимит
        if plan['monthly_limit'] != -1:  # Если не безлимитный
            monthly_usage = self.db.get_monthly_usage(user_id)
            if monthly_usage >= plan['monthly_limit']:
                logging.info(f"User {user_id} reached monthly limit: {monthly_usage}/{plan['monthly_limit']}")
                return False, f"Достигнут месячный лимит ({plan['monthly_limit']} сообщений). Лимит обновится в следующем месяце."
        
        logging.info(f"User {user_id} has access with plan {plan_type}")
        return True, ""
    
    def check_voice_access(self, user_id: int) -> Tuple[bool, str]:
        """
        Проверка доступа пользователя к голосовым сообщениям
        
        Returns:
            Tuple[bool, str]: (доступ разрешен, сообщение об ошибке)
        """
        
        logging.info(f"Starting voice access check for user {user_id}")
        
        # Проверяем, является ли пользователь администратором
        if user_id in self.admin_user_ids:
            logging.info(f"User {user_id} has admin access for voice")
            return True, ""
        
        # Проверяем активную подписку
        subscription = self.db.get_active_subscription(user_id)
        
        if not subscription:
            logging.info(f"User {user_id} has no active subscription for voice")
            return False, "У вас нет активной подписки для голосовых сообщений. Получите пробную подписку командой /trial или купите подписку командой /subscribe."
        
        # Проверяем лимиты
        plan_type = subscription['plan_type']
        logging.info(f"User {user_id} has plan type: {plan_type}")
        
        plan = self.plans.get(plan_type)
        logging.info(f"Available plans: {list(self.plans.keys())}")
        logging.info(f"Plan found: {plan is not None}")
        
        if not plan:
            logging.error(f"User {user_id} has unknown plan type for voice: {plan_type}")
            return False, "Неизвестный тип подписки. Обратитесь к администратору."
        
        # Проверяем лимит голосовых сообщений
        voice_daily_limit = plan.get('voice_daily_limit', 0)
        logging.info(f"User {user_id} voice daily limit: {voice_daily_limit}")
        
        if voice_daily_limit > 0:
            today_voice_usage = self.db.get_today_voice_usage(user_id)
            logging.info(f"User {user_id} today voice usage: {today_voice_usage}")
            
            if today_voice_usage >= voice_daily_limit:
                logging.info(f"User {user_id} reached voice daily limit: {today_voice_usage}/{voice_daily_limit}")
                return False, f"Достигнут дневной лимит голосовых сообщений ({voice_daily_limit}). Лимит обновится завтра."
        else:
            today_voice_usage = 0
        
        logging.info(f"User {user_id} has voice access with plan {plan_type}, usage: {today_voice_usage}/{voice_daily_limit}")
        return True, ""
    
    def get_user_limits_info(self, user_id: int) -> Dict:
        """Получение информации о лимитах пользователя"""
        
        # Проверяем, является ли пользователь администратором
        if user_id in self.admin_user_ids:
            today_usage = self.db.get_today_usage(user_id)
            monthly_usage = self.db.get_monthly_usage(user_id)
            logging.info(f"User {user_id} is admin, usage: today={today_usage}, monthly={monthly_usage}")
            return {
                'has_subscription': True,
                'plan_name': '🔧 Админский доступ',
                'plan_type': 'admin',
                'daily_limit': -1,  # Безлимитно
                'monthly_limit': -1,  # Безлимитно
                'today_usage': today_usage,
                'monthly_usage': monthly_usage,
                'daily_remaining': -1,
                'monthly_remaining': -1,
                'end_date': 'Бессрочно',
                'is_admin': True
            }
        
        subscription = self.db.get_active_subscription(user_id)
        
        if not subscription:
            logging.info(f"User {user_id} has no active subscription")
            return {
                'has_subscription': False,
                'message': 'Нет активной подписки'
            }
        
        plan_type = subscription['plan_type']
        plan = self.plans.get(plan_type)
        
        if not plan:
            logging.error(f"User {user_id} has unknown plan type: {plan_type}")
            return {
                'has_subscription': False,
                'message': 'Неизвестный тип подписки'
            }
        
        today_usage = self.db.get_today_usage(user_id)
        monthly_usage = self.db.get_monthly_usage(user_id)
        
        logging.info(f"User {user_id} has plan {plan_type}, usage: today={today_usage}/{plan['daily_limit']}, monthly={monthly_usage}/{plan['monthly_limit']}")
        
        # Получаем информацию о голосовых сообщениях
        today_voice_usage = self.db.get_today_voice_usage(user_id)
        voice_daily_limit = plan.get('voice_daily_limit', 0)
        
        # Добавляем детальное логирование
        logging.info(f"Voice info for user {user_id}: today_usage={today_voice_usage}, daily_limit={voice_daily_limit}")
        
        result = {
            'has_subscription': True,
            'plan_name': plan['name'],
            'plan_type': plan_type,
            'daily_limit': plan['daily_limit'],
            'monthly_limit': plan['monthly_limit'],
            'today_usage': today_usage,
            'monthly_usage': monthly_usage,
            'daily_remaining': plan['daily_limit'] - today_usage if plan['daily_limit'] != -1 else -1,
            'monthly_remaining': plan['monthly_limit'] - monthly_usage if plan['monthly_limit'] != -1 else -1,
            'voice_daily_limit': voice_daily_limit,
            'today_voice_usage': today_voice_usage,
            'voice_daily_remaining': voice_daily_limit - today_voice_usage if voice_daily_limit != -1 else -1,
            'end_date': subscription['end_date'],
            'is_admin': False
        }
        
        logging.info(f"Returning limits info for user {user_id}: {result}")
        return result
    
    def add_subscription(self, user_id: int, plan_type: str, duration_days: int = 30, is_trial: bool = False) -> bool:
        """Добавление подписки пользователю"""
        logging.info(f"Adding subscription for user {user_id}: plan={plan_type}, duration={duration_days} days, is_trial={is_trial}")
        
        if plan_type not in self.plans:
            logging.error(f"Plan {plan_type} not found in available plans: {list(self.plans.keys())}")
            return False
        
        # Если это пробная подписка, проверяем, не использовал ли пользователь уже пробную версию
        if is_trial and self.db.has_used_trial(user_id):
            logging.info(f"User {user_id} has already used trial subscription")
            return False
        
        success = self.db.add_subscription(user_id, plan_type, duration_days)
        logging.info(f"Database add_subscription result for user {user_id}: {success}")
        
        if success and is_trial:
            # Отмечаем, что пользователь использовал пробную подписку
            trial_marked = self.db.mark_trial_used(user_id)
            logging.info(f"Trial marked as used for user {user_id}: {trial_marked}")
            
            # Обновляем тип пользователя
            user_type_updated = self.db.update_user_type(user_id, plan_type)
            logging.info(f"User type updated for user {user_id}: {user_type_updated}")
        
        logging.info(f"Final add_subscription result for user {user_id}: {success}")
        return success
    
    def add_trial_subscription(self, user_id: int) -> bool:
        """Добавление пробной подписки пользователю"""
        logging.info(f"Adding trial subscription for user {user_id}")
        
        if not TRIAL_SUBSCRIPTION_ENABLED:
            logging.warning(f"Trial subscription disabled for user {user_id}")
            return False
        
        # Проверяем, не использовал ли пользователь уже пробную подписку
        if self.db.has_used_trial(user_id):
            logging.info(f"User {user_id} has already used trial subscription")
            return False
        
        # Добавляем пробную подписку на указанное количество часов
        duration_hours = TRIAL_SUBSCRIPTION_DURATION_HOURS
        plan_type = TRIAL_SUBSCRIPTION_PLAN
        
        logging.info(f"Adding trial subscription for user {user_id}: plan={plan_type}, duration={duration_hours}h")
        
        if plan_type not in self.plans:
            logging.error(f"Plan {plan_type} not found in available plans: {list(self.plans.keys())}")
            return False
        
        # Конвертируем часы в дни для расчета end_date
        duration_days = duration_hours / 24.0
        
        # Добавляем подписку напрямую через базу данных, минуя дублирующую проверку
        success = self.db.add_subscription(user_id, plan_type, duration_days, is_trial=True)
        logging.info(f"Database add_subscription result for user {user_id}: {success}")
        
        if success:
            logging.info(f"Successfully added trial subscription for user {user_id}")
            # Отмечаем, что пользователь использовал пробную подписку
            trial_marked = self.db.mark_trial_used(user_id)
            logging.info(f"Trial marked as used for user {user_id}: {trial_marked}")
            
            # Обновляем тип пользователя
            user_type_updated = self.db.update_user_type(user_id, plan_type)
            logging.info(f"User type updated for user {user_id}: {user_type_updated}")
        else:
            logging.error(f"Failed to add trial subscription for user {user_id}")
        
        logging.info(f"Final add_trial_subscription result for user {user_id}: {success}")
        return success
    
    def get_available_plans(self) -> Dict:
        """Получение доступных планов подписки"""
        logging.info(f"Getting available plans: {list(self.plans.keys())}")
        return self.plans
    
    def format_limits_message(self, user_id: int) -> str:
        """Форматирование сообщения с информацией о лимитах"""
        logging.info(f"Formatting limits message for user {user_id}")
        limits_info = self.get_user_limits_info(user_id)
        
        logging.info(f"Got limits info for user {user_id}: {limits_info}")
        
        if not limits_info['has_subscription']:
            return "❌ У вас нет активной подписки\n\nИспользуйте /subscribe для покупки подписки."
        
        message = f"📊 Информация о подписке\n\n"
        message += f"🎯 План: {limits_info['plan_name']}\n"
        message += f"📅 Действует до: {limits_info['end_date']}\n\n"
        
        # Специальное сообщение для администраторов
        if limits_info.get('is_admin', False):
            message += "🔧 Статус: Администратор\n"
            message += "📈 Дневной лимит: Безлимитно\n"
            message += "📊 Месячный лимит: Безлимитно\n"
            message += "💡 Примечание: У вас есть полный доступ к боту без ограничений\n"
            return message
        
        # Дневные лимиты
        if limits_info['daily_limit'] == -1:
            message += "📈 Дневной лимит: Безлимитно\n"
        else:
            remaining = limits_info['daily_remaining']
            if remaining > 0:
                message += f"📈 Дневной лимит: {limits_info['today_usage']}/{limits_info['daily_limit']} (осталось {remaining})\n"
            else:
                message += f"📈 Дневной лимит: {limits_info['today_usage']}/{limits_info['daily_limit']} (лимит исчерпан)\n"
        
        # Месячные лимиты
        if limits_info['monthly_limit'] == -1:
            message += "📊 Месячный лимит: Безлимитно\n"
        else:
            remaining = limits_info['monthly_remaining']
            if remaining > 0:
                message += f"📊 Месячный лимит: {limits_info['monthly_usage']}/{limits_info['monthly_limit']} (осталось {remaining})\n"
            else:
                message += f"📊 Месячный лимит: {limits_info['monthly_usage']}/{limits_info['monthly_limit']} (лимит исчерпан)\n"
        
        # Голосовые сообщения
        voice_daily_limit = limits_info.get('voice_daily_limit', 0)
        today_voice_usage = limits_info.get('today_voice_usage', 0)
        voice_daily_remaining = limits_info.get('voice_daily_remaining', 0)
        
        logging.info(f"Formatting voice limits for user {user_id}: limit={voice_daily_limit}, usage={today_voice_usage}, remaining={voice_daily_remaining}")
        
        if voice_daily_limit > 0:
            if voice_daily_remaining > 0:
                message += f"🎤 Голосовые сообщения: {today_voice_usage}/{voice_daily_limit} (осталось {voice_daily_remaining})\n"
            else:
                message += f"🎤 Голосовые сообщения: {today_voice_usage}/{voice_daily_limit} (лимит исчерпан)\n"
        elif voice_daily_limit == 0:
            message += f"🎤 Голосовые сообщения: {today_voice_usage}/0 (недоступно)\n"
        
        return message
    
    def format_subscription_plans(self) -> str:
        """Форматирование сообщения с доступными планами"""
        logging.info(f"Formatting subscription plans: {list(self.plans.keys())}")
        
        message = "💳 Доступные планы подписки\n\n"
        
        for plan_key, plan in self.plans.items():
            message += f"🔹 {plan['name']}\n"
            message += f"💰 Цена: {plan['price']} руб.\n"
            message += f"📝 {plan['description']}\n"
            message += f"🔑 Код: {plan_key}\n\n"

        message += "Для покупки подписки используйте команду:\n"
        message += "/subscribe <код_плана>\n\n"
        message += "Например: /subscribe basic"
        
        logging.info(f"Formatted subscription plans message: {message[:100]}...")
        return message
    
    def increment_usage(self, user_id: int) -> bool:
        """Увеличение счетчика использования"""
        logging.info(f"Incrementing usage for user {user_id}")
        result = self.db.increment_usage(user_id)
        logging.info(f"Usage increment result for user {user_id}: {result}")
        return result
