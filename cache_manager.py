import hashlib
import logging
from typing import Optional, Dict
from database import Database
from config import CACHE_ENABLED, CACHE_TTL_HOURS, CACHE_MAX_SIZE

class CacheManager:
    def __init__(self, database: Database):
        import logging
        self.db = database
        self.cache_enabled = CACHE_ENABLED
        self.cache_ttl_hours = CACHE_TTL_HOURS
        self.cache_max_size = CACHE_MAX_SIZE
        logging.info(f"Initialized CacheManager: enabled={self.cache_enabled}, TTL={self.cache_ttl_hours}h, max_size={self.cache_max_size}")
    
    def _generate_message_hash(self, message_text: str) -> str:
        """Генерация хэша для сообщения"""
        import hashlib
        # Нормализуем сообщение: убираем лишние пробелы, приводим к нижнему регистру
        normalized_message = ' '.join(message_text.strip().lower().split())
        message_hash = hashlib.md5(normalized_message.encode('utf-8')).hexdigest()
        return message_hash
    
    def get_cached_response(self, message_text: str) -> Optional[Dict]:
        """Получение кэшированного ответа"""
        if not self.cache_enabled:
            return None
        
        try:
            import logging
            message_hash = self._generate_message_hash(message_text)
            cached_data = self.db.get_cached_response(message_hash)
            
            if cached_data:
                logging.info(f"Cache HIT for message hash: {message_hash[:8]}... (used {cached_data['usage_count']} times)")
                return {
                    'content': cached_data['response_text'],
                    'tokens_used': cached_data['tokens_used'],
                    'from_cache': True,
                    'cache_hits': cached_data['usage_count']
                }
            else:
                logging.info(f"Cache MISS for message hash: {message_hash[:8]}...")
                return None
                
        except Exception as e:
            logging.error(f"Error getting cached response: {e}")
            return None
    
    def cache_response(self, message_text: str, response_text: str, tokens_used: int = 0) -> bool:
        """Сохранение ответа в кэш"""
        if not self.cache_enabled:
            return False
        
        try:
            import logging
            message_hash = self._generate_message_hash(message_text)
            success = self.db.cache_response(message_hash, response_text, tokens_used)
            
            if success:
                logging.info(f"Cached response for message hash: {message_hash[:8]}...")
            
            return success
            
        except Exception as e:
            logging.error(f"Error caching response: {e}")
            return False
    
    def cleanup_old_cache(self) -> bool:
        """Очистка старого кэша"""
        try:
            import logging
            logging.info(f"Cleaning up old cache entries older than {self.cache_ttl_hours} hours")
            return self.db.cleanup_old_cache(self.cache_ttl_hours)
        except Exception as e:
            logging.error(f"Error cleaning up cache: {e}")
            return False
    
    def get_cache_stats(self) -> Dict:
        """Получение статистики кэша"""
        try:
            import logging
            # Используем прямой доступ к базе данных через self.db
            # Получаем общее количество записей в кэше
            total_entries = 0
            total_hits = 0
            
            # Временно отключаем логирование для избежания рекурсии
            try:
                # Простой подсчет через SQL запросы
                import sqlite3
                db_path = self.db.db_path
                with sqlite3.connect(db_path) as conn:
                    cursor = conn.cursor()
                    
                    # Общее количество записей в кэше
                    cursor.execute('SELECT COUNT(*) FROM response_cache')
                    total_entries = cursor.fetchone()[0]
                    
                    # Общее количество использований кэша
                    cursor.execute('SELECT SUM(usage_count) FROM response_cache')
                    total_hits = cursor.fetchone()[0] or 0
                    
            except Exception as db_error:
                logging.error(f"Database error in cache stats: {db_error}")
                total_entries = 0
                total_hits = 0
            
            # Среднее количество использований на запись
            avg_hits = total_hits / total_entries if total_entries > 0 else 0
            
            stats = {
                'total_entries': total_entries,
                'total_hits': total_hits,
                'average_hits_per_entry': round(avg_hits, 2),
                'cache_enabled': self.cache_enabled
            }
            
            logging.info(f"Cache stats: entries={total_entries}, hits={total_hits}, avg_hits={round(avg_hits, 2)}")
            return stats
        except Exception as e:
            logging.error(f"Error getting cache stats: {e}")
            return {
                'total_entries': 0,
                'total_hits': 0,
                'average_hits_per_entry': 0,
                'cache_enabled': self.cache_enabled
            }

    def clear_user_cache(self, user_id: int) -> bool:
        """Очистка кэша конкретного пользователя"""
        try:
            import logging
            logging.info(f"Clearing cache for user {user_id}")
            
            # Получаем все сообщения пользователя
            user_messages = self.db.get_message_history(user_id, limit=1000)
            
            cleared_count = 0
            for message in user_messages:
                if message.get('message_text'):
                    message_hash = self._generate_message_hash(message['message_text'])
                    # Удаляем кэшированный ответ для этого сообщения
                    if self.db.delete_cached_response(message_hash):
                        cleared_count += 1
            
            logging.info(f"Cleared {cleared_count} cache entries for user {user_id}")
            return True
            
        except Exception as e:
            logging.error(f"Error clearing user cache for user {user_id}: {e}")
            return False
