import sqlite3
import datetime
from typing import Optional, Dict, List
import logging
from config import DATABASE_PATH

class Database:
    def __init__(self):
        import logging
        self.db_path = DATABASE_PATH
        logging.info(f"Initializing database at: {self.db_path}")
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных и создание таблиц"""
        import logging
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            logging.info("Creating database tables...")
            
            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    user_type TEXT DEFAULT 'regular',
                    has_used_trial BOOLEAN DEFAULT FALSE,
                    last_request_time TIMESTAMP
                )
            ''')
            
            # Таблица подписок
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS subscriptions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    plan_type TEXT,
                    start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    end_date TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    is_trial BOOLEAN DEFAULT FALSE,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Таблица использования (для отслеживания лимитов)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS usage_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    date DATE DEFAULT CURRENT_DATE,
                    messages_count INTEGER DEFAULT 0,
                    voice_messages_count INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Таблица истории сообщений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS message_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    message_text TEXT,
                    response_text TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    tokens_used INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Таблица кэша ответов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS response_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_hash TEXT UNIQUE,
                    response_text TEXT,
                    tokens_used INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    usage_count INTEGER DEFAULT 1
                )
            ''')
            
            # Таблица для отслеживания лимитов по времени
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS rate_limits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    request_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Создаем индексы для оптимизации
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_message_hash ON response_cache(message_hash)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_rate_limits ON rate_limits(user_id, request_time)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_usage_stats_date ON usage_stats(user_id, date)')
            
            conn.commit()
            logging.info("Database tables created successfully")
    
    def add_user(self, user_id: int, username: str = None, first_name: str = None, last_name: str = None):
        """Добавление нового пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Проверяем, существует ли пользователь
                cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,))
                existing_user = cursor.fetchone()
                
                if existing_user:
                    logging.info(f"User {user_id} already exists, updating info")
                    cursor.execute('''
                        UPDATE users SET username = ?, first_name = ?, last_name = ?
                        WHERE user_id = ?
                    ''', (username, first_name, last_name, user_id))
                else:
                    logging.info(f"Creating new user {user_id}")
                    cursor.execute('''
                        INSERT INTO users (user_id, username, first_name, last_name, user_type, has_used_trial)
                        VALUES (?, ?, ?, ?, 'regular', FALSE)
                    ''', (user_id, username, first_name, last_name))
                
                conn.commit()
                logging.info(f"Successfully added/updated user {user_id}: username={username}, first_name={first_name}, last_name={last_name}")
                return True
        except Exception as e:
            logging.error(f"Error adding user {user_id}: {e}")
            return False
    
    def get_user(self, user_id: int) -> Optional[Dict]:
        """Получение информации о пользователе"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                logging.info(f"Getting user {user_id}")
                
                cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
                user = cursor.fetchone()
                
                if user:
                    columns = [description[0] for description in cursor.description]
                    user_dict = dict(zip(columns, user))
                    logging.info(f"Found user {user_id}: type={user_dict.get('user_type')}, has_used_trial={user_dict.get('has_used_trial')}")
                    return user_dict
                else:
                    logging.info(f"User {user_id} not found in database")
                    return None
        except Exception as e:
            logging.error(f"Error getting user {user_id}: {e}")
            return None
    
    def add_subscription(self, user_id: int, plan_type: str, duration_days: int = 30, is_trial: bool = False):
        """Добавление подписки пользователю"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                logging.info(f"Adding subscription for user {user_id}: plan={plan_type}, duration={duration_days} days, is_trial={is_trial}")
                
                # Проверяем, существует ли пользователь, если нет - создаем
                cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,))
                if not cursor.fetchone():
                    logging.info(f"User {user_id} not found, creating new user")
                    self.add_user(user_id)
                
                # Деактивируем старые подписки
                cursor.execute('''
                    UPDATE subscriptions 
                    SET is_active = FALSE 
                    WHERE user_id = ? AND is_active = TRUE
                ''', (user_id,))
                
                # Добавляем новую подписку
                end_date = datetime.datetime.now() + datetime.timedelta(days=duration_days)
                cursor.execute('''
                    INSERT INTO subscriptions (user_id, plan_type, end_date, is_trial)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, plan_type, end_date, is_trial))
                
                conn.commit()
                logging.info(f"Successfully added subscription for user {user_id}: plan={plan_type}, duration={duration_days} days, is_trial={is_trial}, end_date={end_date}")
                return True
        except Exception as e:
            logging.error(f"Error adding subscription for user {user_id}: {e}")
            return False
    
    def get_active_subscription(self, user_id: int) -> Optional[Dict]:
        """Получение активной подписки пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                logging.info(f"Getting active subscription for user {user_id}")
                
                cursor.execute('''
                    SELECT * FROM subscriptions 
                    WHERE user_id = ? AND is_active = TRUE AND end_date > CURRENT_TIMESTAMP
                    ORDER BY start_date DESC
                    LIMIT 1
                ''', (user_id,))
                subscription = cursor.fetchone()
                
                if subscription:
                    columns = [description[0] for description in cursor.description]
                    subscription_dict = dict(zip(columns, subscription))
                    logging.info(f"Found active subscription for user {user_id}: plan={subscription_dict.get('plan_type')}, end_date={subscription_dict.get('end_date')}, columns={columns}")
                    
                    # Проверяем все подписки пользователя для отладки
                    cursor.execute('''
                        SELECT plan_type, start_date, end_date, is_active, is_trial FROM subscriptions 
                        WHERE user_id = ? ORDER BY start_date DESC
                    ''', (user_id,))
                    all_subscriptions = cursor.fetchall()
                    logging.info(f"All subscriptions for user {user_id}: {all_subscriptions}")
                    
                    return subscription_dict
                else:
                    logging.info(f"No active subscription found for user {user_id}")
                    
                    # Проверяем все подписки пользователя для отладки
                    cursor.execute('''
                        SELECT plan_type, start_date, end_date, is_active, is_trial FROM subscriptions 
                        WHERE user_id = ? ORDER BY start_date DESC
                    ''', (user_id,))
                    all_subscriptions = cursor.fetchall()
                    logging.info(f"All subscriptions for user {user_id}: {all_subscriptions}")
                    
                    return None
        except Exception as e:
            logging.error(f"Error getting subscription for user {user_id}: {e}")
            return None
    
    def increment_usage(self, user_id: int):
        """Увеличение счетчика использования на сегодня"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                today = datetime.date.today()
                
                # Проверяем, есть ли запись на сегодня
                cursor.execute('''
                    SELECT id, messages_count FROM usage_stats 
                    WHERE user_id = ? AND date = ?
                ''', (user_id, today))
                
                existing = cursor.fetchone()
                if existing:
                    # Обновляем существующую запись
                    old_count = existing[1]
                    new_count = old_count + 1
                    cursor.execute('''
                        UPDATE usage_stats 
                        SET messages_count = messages_count + 1 
                        WHERE id = ?
                    ''', (existing[0],))
                    logging.info(f"Incremented usage for user {user_id}: {old_count} -> {new_count}")
                else:
                    # Проверяем, есть ли записи на сегодня с разными форматами даты
                    cursor.execute('''
                        SELECT id, messages_count FROM usage_stats 
                        WHERE user_id = ? AND date LIKE ?
                    ''', (user_id, f"{today}%"))
                    today_like_existing = cursor.fetchone()
                    logging.info(f"Today-like existing record for user {user_id}: {today_like_existing}")
                    
                    if today_like_existing:
                        # Обновляем существующую запись
                        old_count = today_like_existing[1]
                        new_count = old_count + 1
                        cursor.execute('''
                            UPDATE usage_stats 
                            SET messages_count = messages_count + 1 
                            WHERE id = ?
                        ''', (today_like_existing[0],))
                        logging.info(f"Incremented usage for user {user_id} using today-like record: {old_count} -> {new_count}")
                    else:
                        # Создаем новую запись
                        cursor.execute('''
                            INSERT INTO usage_stats (user_id, date, messages_count)
                            VALUES (?, ?, 1)
                        ''', (user_id, today))
                        logging.info(f"Created new usage record for user {user_id}: 1 message today")
                
                conn.commit()
                return True
        except Exception as e:
            logging.error(f"Error incrementing usage: {e}")
            return False
    
    def get_today_usage(self, user_id: int) -> int:
        """Получение количества сообщений за сегодня"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                today = datetime.date.today()
                cursor.execute('''
                    SELECT messages_count FROM usage_stats 
                    WHERE user_id = ? AND date = ?
                ''', (user_id, today))
                
                result = cursor.fetchone()
                today_usage = result[0] if result else 0
                logging.info(f"Today usage for user {user_id}: {today_usage}")
                
                # Если не нашли запись на сегодня, проверяем с разными форматами даты
                if today_usage == 0:
                    cursor.execute('''
                        SELECT messages_count FROM usage_stats
                        WHERE user_id = ? AND date LIKE ?
                    ''', (user_id, f"{today}%"))
                    today_like_result = cursor.fetchone()
                    if today_like_result:
                        today_usage = today_like_result[0]
                        logging.info(f"Found today-like usage for user {user_id}: {today_usage}")
                
                return today_usage
        except Exception as e:
            logging.error(f"Error getting today usage: {e}")
            return 0
    
    def get_monthly_usage(self, user_id: int) -> int:
        """Получение количества сообщений за текущий месяц"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                current_month = datetime.date.today().replace(day=1)
                cursor.execute('''
                    SELECT SUM(messages_count) FROM usage_stats 
                    WHERE user_id = ? AND date >= ?
                ''', (user_id, current_month))
                
                result = cursor.fetchone()
                monthly_usage = result[0] if result[0] else 0
                logging.info(f"Monthly usage for user {user_id}: {monthly_usage}")
                
                # Если не нашли записи за месяц, проверяем с разными форматами даты
                if monthly_usage == 0:
                    cursor.execute('''
                        SELECT SUM(messages_count) FROM usage_stats 
                        WHERE user_id = ? AND date LIKE ?
                    ''', (user_id, f"{current_month}%"))
                    month_like_result = cursor.fetchone()
                    if month_like_result and month_like_result[0]:
                        monthly_usage = month_like_result[0]
                        logging.info(f"Found month-like usage for user {user_id}: {monthly_usage}")
                
                return monthly_usage
        except Exception as e:
            logging.error(f"Error getting monthly usage: {e}")
            return 0
    
    def increment_voice_usage(self, user_id: int):
        """Увеличение счетчика голосовых сообщений на сегодня"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                today = datetime.date.today()
                
                logging.info(f"Incrementing voice usage for user {user_id} on date: {today}")
                logging.info(f"Date type: {type(today)}, date value: {today}")
                
                # Проверяем, есть ли запись на сегодня
                cursor.execute('''
                    SELECT id, voice_messages_count FROM usage_stats 
                    WHERE user_id = ? AND date = ?
                ''', (user_id, today))
                
                existing = cursor.fetchone()
                logging.info(f"Existing voice usage record for user {user_id} on {today}: {existing}")
                
                if existing:
                    # Обновляем существующую запись
                    old_count = existing[1]
                    new_count = old_count + 1
                    cursor.execute('''
                        UPDATE usage_stats 
                        SET voice_messages_count = voice_messages_count + 1 
                        WHERE id = ?
                    ''', (existing[0],))
                    logging.info(f"Incremented voice usage for user {user_id}: {old_count} -> {new_count}")
                else:
                    # Проверяем, есть ли записи на сегодня с разными форматами даты
                    cursor.execute('''
                        SELECT id, voice_messages_count FROM usage_stats 
                        WHERE user_id = ? AND date LIKE ?
                    ''', (user_id, f"{today}%"))
                    today_like_existing = cursor.fetchone()
                    logging.info(f"Today-like existing record for user {user_id}: {today_like_existing}")
                    
                    if today_like_existing:
                        # Обновляем существующую запись
                        old_count = today_like_existing[1]
                        new_count = old_count + 1
                        cursor.execute('''
                            UPDATE usage_stats 
                            SET voice_messages_count = voice_messages_count + 1 
                            WHERE id = ?
                        ''', (today_like_existing[0],))
                        logging.info(f"Incremented voice usage for user {user_id} using today-like record: {old_count} -> {new_count}")
                    else:
                        # Создаем новую запись
                        cursor.execute('''
                            INSERT INTO usage_stats (user_id, date, voice_messages_count)
                            VALUES (?, ?, 1)
                        ''', (user_id, today))
                        logging.info(f"Created new voice usage record for user {user_id}: 1 voice message today")
                
                conn.commit()
                logging.info(f"Successfully incremented voice usage for user {user_id} on {today}")
                return True
        except Exception as e:
            logging.error(f"Error incrementing voice usage for user {user_id}: {e}")
            return False
    
    def get_today_voice_usage(self, user_id: int) -> int:
        """Получение количества голосовых сообщений за сегодня"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                today = datetime.date.today()
                
                # Добавляем дополнительное логирование для отладки
                logging.info(f"Checking voice usage for user {user_id} on date: {today}")
                logging.info(f"Date type: {type(today)}, date value: {today}")
                
                cursor.execute('''
                    SELECT voice_messages_count FROM usage_stats
                    WHERE user_id = ? AND date = ?
                ''', (user_id, today))
                
                result = cursor.fetchone()
                today_voice_usage = result[0] if result else 0
                logging.info(f"Today voice usage for user {user_id}: {today_voice_usage}")
                
                # Если не нашли запись на сегодня, проверяем с разными форматами даты
                if today_voice_usage == 0:
                    cursor.execute('''
                        SELECT voice_messages_count FROM usage_stats
                        WHERE user_id = ? AND date LIKE ?
                    ''', (user_id, f"{today}%"))
                    today_like_result = cursor.fetchone()
                    if today_like_result:
                        today_voice_usage = today_like_result[0]
                        logging.info(f"Found today-like voice usage for user {user_id}: {today_voice_usage}")
                
                # Проверяем, есть ли записи в таблице для этого пользователя
                cursor.execute('''
                    SELECT COUNT(*) FROM usage_stats WHERE user_id = ?
                ''', (user_id,))
                total_records = cursor.fetchone()[0]
                logging.info(f"Total usage records for user {user_id}: {total_records}")
                
                # Проверяем все записи для этого пользователя
                cursor.execute('''
                    SELECT date, voice_messages_count FROM usage_stats
                    WHERE user_id = ? ORDER BY date DESC
                ''', (user_id,))
                all_records = cursor.fetchall()
                logging.info(f"All usage records for user {user_id}: {all_records}")
                
                # Проверяем, есть ли записи на сегодня с разными форматами даты
                cursor.execute('''
                    SELECT date, voice_messages_count FROM usage_stats
                    WHERE user_id = ? AND date LIKE ?
                ''', (user_id, f"{today}%"))
                today_like_records = cursor.fetchall()
                logging.info(f"Today-like records for user {user_id}: {today_like_records}")
                
                return today_voice_usage
        except Exception as e:
            logging.error(f"Error getting today voice usage for user {user_id}: {e}")
            return 0
    
    def add_message_history(self, user_id: int, message_text: str, response_text: str, tokens_used: int = 0):
        """Добавление сообщения в историю"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO message_history (user_id, message_text, response_text, tokens_used)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, message_text, response_text, tokens_used))
                conn.commit()
                logging.info(f"Added message history for user {user_id}: tokens={tokens_used}")
                return True
        except Exception as e:
            logging.error(f"Error adding message history: {e}")
            return False

    def get_message_history(self, user_id: int, limit: int = 20) -> List[Dict]:
        """Получение последних сообщений пользователя для контекста диалога"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(
                    '''
                    SELECT id, user_id, message_text, response_text, timestamp, tokens_used
                    FROM message_history
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    ''',
                    (user_id, limit)
                )
                rows = cursor.fetchall()
                # Возвращаем в хронологическом порядке: от старых к новым
                history = [dict(row) for row in reversed(rows)]
                logging.info(f"Retrieved message history for user {user_id}: {len(history)} messages")
                return history
        except Exception as e:
            logging.error(f"Error getting message history: {e}")
            return []

    def clear_message_history(self, user_id: int) -> bool:
        """Полный сброс истории сообщений пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM message_history WHERE user_id = ?', (user_id,))
                conn.commit()
                logging.info(f"Cleared message history for user {user_id}")
                return True
        except Exception as e:
            logging.error(f"Error clearing message history: {e}")
            return False
    
    def get_user_stats(self, user_id: int) -> Dict:
        """Получение статистики пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Общее количество сообщений
                cursor.execute('SELECT COUNT(*) FROM message_history WHERE user_id = ?', (user_id,))
                total_messages = cursor.fetchone()[0]
                
                # Общее количество токенов
                cursor.execute('SELECT SUM(tokens_used) FROM message_history WHERE user_id = ?', (user_id,))
                total_tokens = cursor.fetchone()[0] or 0
                
                stats = {
                    'total_messages': total_messages,
                    'total_tokens': total_tokens,
                    'today_usage': self.get_today_usage(user_id),
                    'monthly_usage': self.get_monthly_usage(user_id)
                }
                
                logging.info(f"User {user_id} stats: messages={total_messages}, tokens={total_tokens}")
                return stats
        except Exception as e:
            logging.error(f"Error getting user stats: {e}")
            return {'total_messages': 0, 'total_tokens': 0, 'today_usage': 0, 'monthly_usage': 0}
    
    def get_cached_response(self, message_hash: str) -> Optional[Dict]:
        """Получение кэшированного ответа"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT response_text, tokens_used, usage_count 
                    FROM response_cache 
                    WHERE message_hash = ? AND 
                    datetime(created_at, '+24 hours') > datetime('now')
                ''', (message_hash,))
                
                result = cursor.fetchone()
                if result:
                    # Обновляем счетчик использования
                    cursor.execute('''
                        UPDATE response_cache 
                        SET last_used = CURRENT_TIMESTAMP, usage_count = usage_count + 1 
                        WHERE message_hash = ?
                    ''', (message_hash,))
                    conn.commit()
                    
                    cached_response = {
                        'response_text': result[0],
                        'tokens_used': result[1],
                        'usage_count': result[2] + 1
                    }
                    logging.info(f"Found cached response for hash {message_hash[:10]}...: usage_count={result[2] + 1}")
                    return cached_response
                else:
                    logging.info(f"No cached response found for hash {message_hash[:10]}...")
                    return None
        except Exception as e:
            logging.error(f"Error getting cached response: {e}")
            return None
    
    def cache_response(self, message_hash: str, response_text: str, tokens_used: int = 0) -> bool:
        """Сохранение ответа в кэш"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO response_cache 
                    (message_hash, response_text, tokens_used, created_at, last_used, usage_count)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1)
                ''', (message_hash, response_text, tokens_used))
                conn.commit()
                logging.info(f"Cached response for hash {message_hash[:10]}...: tokens={tokens_used}")
                return True
        except Exception as e:
            logging.error(f"Error caching response: {e}")
            return False

    def delete_cached_response(self, message_hash: str) -> bool:
        """Удаление кэшированного ответа"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM response_cache WHERE message_hash = ?', (message_hash,))
                conn.commit()
                logging.info(f"Deleted cached response for hash {message_hash[:10]}...")
                return True
        except Exception as e:
            logging.error(f"Error deleting cached response: {e}")
            return False
    
    def get_user_type(self, user_id: int) -> str:
        """Получение типа пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                logging.info(f"Getting user type for user {user_id}")
                
                cursor.execute('SELECT user_type FROM users WHERE user_id = ?', (user_id,))
                result = cursor.fetchone()
                user_type = result[0] if result else 'regular'
                logging.info(f"User {user_id} type: {user_type}")
                return user_type
        except Exception as e:
            logging.error(f"Error getting user type for user {user_id}: {e}")
            return 'regular'
    
    def update_user_type(self, user_id: int, user_type: str) -> bool:
        """Обновление типа пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                logging.info(f"Updating user type for user {user_id}: {user_type}")
                
                cursor.execute('UPDATE users SET user_type = ? WHERE user_id = ?', (user_type, user_id))
                conn.commit()
                logging.info(f"Successfully updated user type for user {user_id}: {user_type}")
                return True
        except Exception as e:
            logging.error(f"Error updating user type for user {user_id}: {e}")
            return False
    
    def has_used_trial(self, user_id: int) -> bool:
        """Проверка, использовал ли пользователь пробную подписку"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                logging.info(f"Checking trial usage for user {user_id}")
                
                cursor.execute('SELECT has_used_trial FROM users WHERE user_id = ?', (user_id,))
                result = cursor.fetchone()
                
                if result:
                    has_used = bool(result[0])
                    logging.info(f"User {user_id} trial usage check: {has_used}")
                    return has_used
                else:
                    # Если пользователя нет в базе, создаем его
                    logging.info(f"User {user_id} not found, creating new user")
                    self.add_user(user_id)
                    return False
        except Exception as e:
            logging.error(f"Error checking trial usage for user {user_id}: {e}")
            return False
    
    def mark_trial_used(self, user_id: int) -> bool:
        """Отметка о использовании пробной подписки"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                logging.info(f"Marking trial as used for user {user_id}")
                
                cursor.execute('UPDATE users SET has_used_trial = TRUE WHERE user_id = ?', (user_id,))
                conn.commit()
                logging.info(f"Successfully marked trial as used for user {user_id}")
                return True
        except Exception as e:
            logging.error(f"Error marking trial as used for user {user_id}: {e}")
            return False
    
    def add_rate_limit_record(self, user_id: int) -> bool:
        """Добавление записи о запросе для отслеживания лимитов"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO rate_limits (user_id, request_time)
                    VALUES (?, CURRENT_TIMESTAMP)
                ''', (user_id,))
                conn.commit()
                logging.info(f"Added rate limit record for user {user_id}")
                return True
        except Exception as e:
            logging.error(f"Error adding rate limit record: {e}")
            return False
    
    def get_requests_count(self, user_id: int, minutes: int = 1) -> int:
        """Получение количества запросов за указанное количество минут"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(*) FROM rate_limits 
                    WHERE user_id = ? AND 
                    request_time > datetime('now', '-{} minutes')
                '''.format(minutes), (user_id,))
                result = cursor.fetchone()
                count = result[0] if result else 0
                logging.info(f"User {user_id} requests count in last {minutes} minutes: {count}")
                return count
        except Exception as e:
            logging.error(f"Error getting requests count: {e}")
            return 0
    
    def cleanup_old_rate_limits(self, hours: int = 24) -> bool:
        """Очистка старых записей о лимитах"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM rate_limits 
                    WHERE request_time < datetime('now', '-{} hours')
                '''.format(hours))
                conn.commit()
                logging.info(f"Cleaned up old rate limit records older than {hours} hours")
                return True
        except Exception as e:
            logging.error(f"Error cleaning up old rate limits: {e}")
            return False
    
    def cleanup_old_cache(self, hours: int = 24) -> bool:
        """Очистка старого кэша"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM response_cache 
                    WHERE created_at < datetime('now', '-{} hours')
                '''.format(hours))
                conn.commit()
                logging.info(f"Cleaned up old cache entries older than {hours} hours")
                return True
        except Exception as e:
            logging.error(f"Error cleaning up old cache: {e}")
            return False

    def get_total_users_count(self) -> int:
        """Получение общего количества пользователей"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT COUNT(*) FROM users')
                result = cursor.fetchone()
                count = result[0] if result else 0
                logging.info(f"Total users count: {count}")
                return count
        except Exception as e:
            logging.error(f"Error getting total users count: {e}")
            return 0

    def get_active_users_count(self) -> int:
        """Получение количества пользователей с активными подписками"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(DISTINCT user_id) FROM subscriptions 
                    WHERE expires_at > datetime('now')
                ''')
                result = cursor.fetchone()
                count = result[0] if result else 0
                logging.info(f"Active users count: {count}")
                return count
        except Exception as e:
            logging.error(f"Error getting active users count: {e}")
            return 0

    def get_trial_users_count(self) -> int:
        """Получение количества пользователей с пробными подписками"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(*) FROM subscriptions 
                    WHERE plan_type = 'trial' AND expires_at > datetime('now')
                ''')
                result = cursor.fetchone()
                count = result[0] if result else 0
                logging.info(f"Trial users count: {count}")
                return count
        except Exception as e:
            logging.error(f"Error getting trial users count: {e}")
            return 0

    def get_total_messages_count(self) -> int:
        """Получение общего количества сообщений"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT COUNT(*) FROM message_history')
                result = cursor.fetchone()
                count = result[0] if result else 0
                logging.info(f"Total messages count: {count}")
                return count
        except Exception as e:
            logging.error(f"Error getting total messages count: {e}")
            return 0

    def get_total_tokens_count(self) -> int:
        """Получение общего количества использованных токенов"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT SUM(tokens_used) FROM message_history')
                result = cursor.fetchone()
                count = result[0] if result else 0
                logging.info(f"Total tokens count: {count}")
                return count
        except Exception as e:
            logging.error(f"Error getting total tokens count: {e}")
            return 0
