import requests
import json
import logging
from typing import Optional, Dict, Any, List
from config import DEEPSEEK_API_KEY, DEEPSEEK_API_URL, DEFAULT_MODEL

class DeepSeekAPI:
    def __init__(self):
        import logging
        self.api_key = DEEPSEEK_API_KEY
        self.api_url = DEEPSEEK_API_URL
        self.model = DEFAULT_MODEL
        
        logging.info(f"Initialized DeepSeek API client with model: {self.model}")
        # Не падаем при отсутствии API ключа, просто логируем предупреждение
        if not self.api_key:
            logging.warning("DeepSeek API key is not configured. Bot will work in demo mode.")
    
    def send_message(self, message: str, system_prompt: str = None, max_tokens: int = 2000) -> Optional[Dict[str, Any]]:
        """
        Отправка сообщения в DeepSeek API
        
        Args:
            message: Сообщение пользователя
            system_prompt: Системный промпт (опционально)
            max_tokens: Максимальное количество токенов в ответе
            
        Returns:
            Dict с ответом API или None в случае ошибки
        """
        # Если API ключ не настроен, возвращаем демо-ответ
        if not self.api_key:
            logging.info("API key not configured, returning demo response")
            demo_response = f"🤖 **Демо-режим**\n\nВаше сообщение: {message}\n\nЭто демо-ответ, так как API ключ не настроен. Для полноценной работы настройте DEEPSEEK_API_KEY в файле .env"
            return {
                'content': demo_response,
                'tokens_used': len(message.split()),
                'prompt_tokens': len(message.split()),
                'completion_tokens': len(demo_response.split())
            }
        
        try:
            logging.info(f"Sending message to DeepSeek API: {message[:50]}...")
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            messages = []
            
            # Добавляем системный промпт если указан
            if system_prompt:
                messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            
            # Добавляем сообщение пользователя
            messages.append({
                "role": "user",
                "content": message
            })
            
            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": 0.7,
                "stream": False
            }
            
            logging.info(f"Making POST request to {self.api_url}")
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            logging.info(f"Received response with status {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                
                # Извлекаем ответ из API
                if 'choices' in result and len(result['choices']) > 0:
                    content = result['choices'][0]['message']['content']
                    usage = result.get('usage', {})
                    
                    logging.info(f"Successfully extracted content: {len(content)} characters, tokens: {usage.get('total_tokens', 0)}")
                    return {
                        'content': content,
                        'tokens_used': usage.get('total_tokens', 0),
                        'prompt_tokens': usage.get('prompt_tokens', 0),
                        'completion_tokens': usage.get('completion_tokens', 0)
                    }
                else:
                    logging.error(f"Unexpected API response format: {result}")
                    return None
            else:
                logging.error(f"API request failed with status {response.status_code}: {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            logging.error(f"Request error: {e}")
            return None
        except json.JSONDecodeError as e:
            logging.error(f"JSON decode error: {e}")
            return None
        except Exception as e:
            logging.error(f"Unexpected error in DeepSeek API: {e}")
            return None
    
    def test_connection(self) -> bool:
        """Тестирование подключения к API"""
        try:
            import logging
            logging.info("Testing DeepSeek API connection")
            test_message = "Привет! Это тестовое сообщение."
            result = self.send_message(test_message, max_tokens=50)
            success = result is not None
            logging.info(f"Connection test {'succeeded' if success else 'failed'}")
            return success
        except Exception as e:
            logging.error(f"Connection test failed: {e}")
            return False

    def send_messages(self, messages: List[Dict[str, str]], max_tokens: int = 2000) -> Optional[Dict[str, Any]]:
        """
        Отправка списка сообщений (контекстный диалог) в DeepSeek API.

        Args:
            messages: Список сообщений формата [{"role": "user|assistant|system", "content": "..."}]
            max_tokens: Максимальное количество токенов в ответе

        Returns:
            Dict с ответом API или None в случае ошибки
        """
        if not self.api_key:
            # Демо-ответ с учетом последнего пользовательского сообщения
            last_user = next((m for m in reversed(messages) if m.get("role") == "user"), None)
            user_content = last_user.get("content") if last_user else ""
            demo_response = f"🤖 **Демо-режим**\n\nВаше сообщение: {user_content}\n\nЭто демо-ответ, так как API ключ не настроен. Для полноценной работы настройте DEEPSEEK_API_KEY в файле .env"
            return {
                'content': demo_response,
                'tokens_used': len(user_content.split()),
                'prompt_tokens': len(user_content.split()),
                'completion_tokens': len(demo_response.split())
            }

        try:
            logging.info(f"Sending request to DeepSeek API with {len(messages)} messages")
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": 0.7,
                "stream": False
            }

            logging.info(f"Making POST request to {self.api_url}")
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=60  # Увеличиваем таймаут с 30 до 60 секунд
            )

            logging.info(f"Received response with status {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                logging.info(f"Parsed JSON response: {len(result)} keys")
                if 'choices' in result and len(result['choices']) > 0:
                    content = result['choices'][0]['message']['content']
                    usage = result.get('usage', {})
                    logging.info(f"Extracted content: {len(content)} characters")
                    return {
                        'content': content,
                        'tokens_used': usage.get('total_tokens', 0),
                        'prompt_tokens': usage.get('prompt_tokens', 0),
                        'completion_tokens': usage.get('completion_tokens', 0)
                    }
                else:
                    logging.error(f"Unexpected API response format: {result}")
                    return None
            else:
                logging.error(f"API request failed with status {response.status_code}: {response.text}")
                return None
        except requests.exceptions.RequestException as e:
            logging.error(f"Request error: {e}")
            return None
        except json.JSONDecodeError as e:
            logging.error(f"JSON decode error: {e}")
            return None
        except Exception as e:
            logging.error(f"Unexpected error in DeepSeek API: {e}")
            return None
    
    def get_available_models(self) -> list:
        """Получение списка доступных моделей (если API поддерживает)"""
        import logging
        # DeepSeek может не поддерживать endpoint для списка моделей
        # Возвращаем известные модели
        models = [
            "deepseek-chat",
            "deepseek-coder",
            "deepseek-chat:33b",
            "deepseek-chat:67b"
        ]
        logging.info(f"Available DeepSeek models: {models}")
        return models
    
    def set_model(self, model: str):
        """Установка модели для использования"""
        import logging
        logging.info(f"Setting DeepSeek model to: {model}")
        self.model = model
