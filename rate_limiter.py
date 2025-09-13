import logging
from typing import Tuple, Dict
from database import Database
from config import RATE_LIMIT_ENABLED, USER_TYPES, SUBSCRIPTION_PLANS, ADMIN_USER_IDS

class RateLimiter:
    def __init__(self, database: Database):
        import logging
        self.db = database
        self.rate_limit_enabled = RATE_LIMIT_ENABLED
        self.user_types = USER_TYPES
        self.subscription_plans = SUBSCRIPTION_PLANS
        self.admin_user_ids = ADMIN_USER_IDS
        logging.info(f"Initialized RateLimiter: enabled={self.rate_limit_enabled}, {len(self.subscription_plans)} plans, {len(self.admin_user_ids)} admin users")
    
    def check_rate_limits(self, user_id: int) -> Tuple[bool, str]:
        """
        Проверка лимитов запросов для пользователя
        
        Returns:
            Tuple[bool, str]: (лимит не превышен, сообщение об ошибке)
        """
        import logging
        
        if not self.rate_limit_enabled:
            return True, ""
        
        # Администраторы не ограничены
        if user_id in self.admin_user_ids:
            logging.info(f"User {user_id} is admin, no rate limits")
            return True, ""
        
        # Получаем активную подписку
        subscription = self.db.get_active_subscription(user_id)
        
        if not subscription:
            # Обычный пользователь без подписки
            logging.info(f"User {user_id} has no active subscription")
            return False, "У вас нет активной подписки. Используйте /subscribe для покупки подписки."
        
        plan_type = subscription['plan_type']
        plan = self.subscription_plans.get(plan_type)
        
        if not plan:
            logging.error(f"User {user_id} has unknown plan type: {plan_type}")
            return False, "Неизвестный тип подписки. Обратитесь к администратору."
        
        # Проверяем лимиты по времени
        requests_per_minute = plan.get('requests_per_minute', 0)
        requests_per_hour = plan.get('requests_per_hour', 0)
        
        # Проверяем лимит в минуту
        if requests_per_minute > 0:
            minute_requests = self.db.get_requests_count(user_id, 1)
            if minute_requests >= requests_per_minute:
                logging.info(f"User {user_id} exceeded minute rate limit: {minute_requests}/{requests_per_minute}")
                return False, f"Превышен лимит запросов в минуту ({requests_per_minute}). Попробуйте через минуту."
        
        # Проверяем лимит в час
        if requests_per_hour > 0:
            hour_requests = self.db.get_requests_count(user_id, 60)
            if hour_requests >= requests_per_hour:
                logging.info(f"User {user_id} exceeded hour rate limit: {hour_requests}/{requests_per_hour}")
                return False, f"Превышен лимит запросов в час ({requests_per_hour}). Попробуйте через час."
        
        logging.info(f"User {user_id} passed rate limit check: plan={plan_type}, minute_limit={requests_per_minute}, hour_limit={requests_per_hour}")
        return True, ""
    
    def record_request(self, user_id: int) -> bool:
        """Запись о выполненном запросе"""
        import logging
        
        if not self.rate_limit_enabled:
            return True
        
        try:
            logging.info(f"Recording request for user {user_id}")
            return self.db.add_rate_limit_record(user_id)
        except Exception as e:
            logging.error(f"Error recording request: {e}")
            return False
    
    def get_rate_limit_info(self, user_id: int) -> Dict:
        """Получение информации о лимитах пользователя"""
        import logging
        
        if user_id in self.admin_user_ids:
            logging.info(f"User {user_id} is admin, no rate limits")
            return {
                'is_admin': True,
                'requests_per_minute': -1,
                'requests_per_hour': -1,
                'current_minute_requests': 0,
                'current_hour_requests': 0,
                'minute_remaining': -1,
                'hour_remaining': -1
            }
        
        subscription = self.db.get_active_subscription(user_id)
        
        if not subscription:
            logging.info(f"User {user_id} has no active subscription")
            return {
                'is_admin': False,
                'has_subscription': False,
                'message': 'Нет активной подписки'
            }
        
        plan_type = subscription['plan_type']
        plan = self.subscription_plans.get(plan_type)
        
        if not plan:
            logging.error(f"User {user_id} has unknown plan type: {plan_type}")
            return {
                'is_admin': False,
                'has_subscription': False,
                'message': 'Неизвестный тип подписки'
            }
        
        requests_per_minute = plan.get('requests_per_minute', 0)
        requests_per_hour = plan.get('requests_per_hour', 0)
        
        current_minute_requests = self.db.get_requests_count(user_id, 1)
        current_hour_requests = self.db.get_requests_count(user_id, 60)
        
        logging.info(f"User {user_id} rate limit info: plan={plan_type}, minute={current_minute_requests}/{requests_per_minute}, hour={current_hour_requests}/{requests_per_hour}")
        
        return {
            'is_admin': False,
            'has_subscription': True,
            'plan_name': plan['name'],
            'requests_per_minute': requests_per_minute,
            'requests_per_hour': requests_per_hour,
            'current_minute_requests': current_minute_requests,
            'current_hour_requests': current_hour_requests,
            'minute_remaining': max(0, requests_per_minute - current_minute_requests) if requests_per_minute > 0 else -1,
            'hour_remaining': max(0, requests_per_hour - current_hour_requests) if requests_per_hour > 0 else -1
        }
    
    def cleanup_old_records(self) -> bool:
        """Очистка старых записей о лимитах"""
        try:
            import logging
            logging.info("Cleaning up old rate limit records older than 24 hours")
            return self.db.cleanup_old_rate_limits(24)  # Очищаем записи старше 24 часов
        except Exception as e:
            logging.error(f"Error cleaning up rate limit records: {e}")
            return False
