"""
Голосовая интеграция для DeepSeek Bot
Поддерживает распознавание речи и синтез речи
"""

import logging
import asyncio
import tempfile
import os
import re
from typing import Optional, Tuple, Dict, Any

logger = logging.getLogger(__name__)

class VoiceIntegration:
    """Голосовая интеграция с реальным распознаванием речи"""
    
    def __init__(self):
        import logging
        logging.info("Initializing voice integration")
        
        self.voice_available = True
        self.recognizer = None
        
        try:
            import speech_recognition as sr
            self.recognizer = sr.Recognizer()
            self.recognizer.energy_threshold = 4000
            self.recognizer.dynamic_energy_threshold = True
            logging.info("Speech recognition initialized successfully")
        except ImportError as e:
            logging.warning(f"SpeechRecognition not available: {e}")
            self.voice_available = False
        
        try:
            from pydub import AudioSegment
            self.audio_processor = AudioSegment
            logging.info("Audio processing initialized successfully")
        except ImportError as e:
            logging.warning(f"Audio processing not available: {e}")
            self.audio_processor = None
        
        logging.info(f"Voice integration initialization completed: available={self.voice_available}")
    
    def clean_text_for_tts(self, text: str) -> str:
        """
        Очищает текст от markdown разметки и специальных символов для TTS
        
        Args:
            text: Исходный текст с markdown разметкой
        
        Returns:
            str: Очищенный текст для озвучивания
        """
        if not text:
            return ""
        
        # Убираем markdown разметку
        # Убираем **жирный текст**
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        # Убираем *курсив*
        text = re.sub(r'\*(.*?)\*', r'\1', text)
        # Убираем `код`
        text = re.sub(r'`(.*?)`', r'\1', text)
        # Убираем # заголовки
        text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
        # Убираем [ссылки](url)
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
        # Убираем эмодзи и специальные символы, которые плохо озвучиваются
        text = re.sub(r'[🎤🎯📊💡🔧🎁💳♻️❓🔙📋🎨❌✅🚀💾📝📚🤖🎉]', '', text)
        # Убираем множественные пробелы
        text = re.sub(r'\s+', ' ', text)
        # Убираем пробелы в начале и конце
        text = text.strip()
        
        # Заменяем специальные символы на слова (только те, которые нужны для понимания)
        replacements = {
            '#': 'решетка',
            '*': 'звездочка',
            '_': 'подчеркивание',
            '`': 'обратная кавычка',
            '~': 'тильда',
            '|': 'вертикальная черта',
            '\\': 'обратный слеш',
            '/': 'слеш',
            '[': 'открывающая скобка',
            ']': 'закрывающая скобка',
            '(': 'открывающая круглая скобка',
            ')': 'закрывающая круглая скобка',
            '{': 'открывающая фигурная скобка',
            '}': 'закрывающая фигурная скобка',
            '<': 'меньше',
            '>': 'больше',
            '=': 'равно',
            '+': 'плюс',
            '-': 'минус',
            # Убираем знаки препинания полностью вместо замены на слова
            # '!': 'восклицательный знак',
            # '?': 'вопросительный знак',
            # '.': 'точка',
            # ',': 'запятая',
            # ':': 'двоеточие',
            # ';': 'точка с запятой',
            '"': 'кавычка',
            "'": 'апостроф',
        }
        
        for symbol, replacement in replacements.items():
            text = text.replace(symbol, f' {replacement} ')
        
        # Убираем знаки препинания полностью
        punctuation_to_remove = r'[.,!?;:(){}[\]"\'`~@#$%^&*+=|\\/<>]'
        text = re.sub(punctuation_to_remove, ' ', text)
        
        # Убираем множественные пробелы после замен
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        logging.info(f"Text cleaned for TTS: original length={len(text)}, cleaned length={len(text)}")
        return text
    
    async def process_voice_message(self, voice_data: bytes, language: str = "ru") -> Tuple[bool, str]:
        """
        Обрабатывает голосовое сообщение с реальным распознаванием речи
        
        Args:
            voice_data: Байты голосового файла
            language: Язык для распознавания
        
        Returns:
            Tuple[bool, str]: (успех, текст или ошибка)
        """
        import logging
        logging.info(f"Processing voice message: {len(voice_data)} bytes, language: {language}")
        
        if not self.voice_available or not self.recognizer:
            logging.warning("Voice functions not available")
            return False, "Голосовые функции недоступны. Установите необходимые библиотеки."
        
        temp_file_path = None
        
        try:
            # Создаем временный файл для аудио
            with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as temp_file:
                temp_file.write(voice_data)
                temp_file_path = temp_file.name
            
            logger.info(f"Created temporary OGG file: {temp_file_path}")
            
            # Пробуем загрузить аудио через pydub
            if self.audio_processor:
                try:
                    # Пробуем загрузить OGG файл
                    audio = self.audio_processor.from_file(temp_file_path, format="ogg")
                    
                    # Конвертируем в WAV
                    wav_path = temp_file_path.replace(".ogg", ".wav")
                    audio.export(wav_path, format="wav")
                    logger.info(f"Successfully converted OGG to WAV: {wav_path}")
                    
                    # Используем WAV файл для распознавания
                    with open(wav_path, 'rb') as audio_file:
                        # Создаем AudioFile объект для SpeechRecognition
                        from speech_recognition import AudioFile
                        with AudioFile(audio_file) as source:
                            audio_data = self.recognizer.record(source)
                    
                    # Очищаем WAV файл
                    os.unlink(wav_path)
                    
                except Exception as e:
                    logger.error(f"Failed to process OGG file: {e}")
                    # Пробуем альтернативный метод - сохраняем как WAV напрямую
                    try:
                        # Создаем WAV файл напрямую из OGG данных
                        wav_path = temp_file_path.replace(".ogg", ".wav")
                        
                        # Пробуем использовать встроенные возможности Python
                        import wave
                        import struct
                        
                        # Это упрощенный подход - может не работать для всех OGG файлов
                        # Но попробуем
                        with open(temp_file_path, 'rb') as ogg_file:
                            ogg_data = ogg_file.read()
                        
                        # Создаем простой WAV заголовок
                        sample_rate = 16000
                        channels = 1
                        bits_per_sample = 16
                        
                        # Простой WAV заголовок
                        wav_header = struct.pack('<4sI4s4sIHHIIHH4sI',
                            b'RIFF', 0, b'WAVE', b'fmt ', 16, 1, channels, sample_rate,
                            sample_rate * channels * bits_per_sample // 8,
                            channels * bits_per_sample // 8, bits_per_sample, b'data', 0)
                        
                        # Записываем WAV файл (это упрощенный подход)
                        with open(wav_path, 'wb') as wav_file:
                            wav_file.write(wav_header)
                            # Пропускаем OGG заголовок и записываем данные
                            wav_file.write(ogg_data[100:])  # Пропускаем первые 100 байт
                        
                        # Пробуем загрузить через pydub
                        audio = self.audio_processor.from_file(wav_path, format="wav")
                        
                        # Используем для распознавания
                        with open(wav_path, 'rb') as audio_file:
                            from speech_recognition import AudioFile
                            with AudioFile(audio_file) as source:
                                audio_data = self.recognizer.record(source)
                        
                        # Очищаем WAV файл
                        os.unlink(wav_path)
                        logger.info("Successfully processed OGG using alternative method")
                        
                    except Exception as alt_e:
                        logger.error(f"Alternative method also failed: {alt_e}")
                        return False, "❌ Не удалось обработать голосовое сообщение. Установите FFmpeg для поддержки OGG формата.\n\n📋 Инструкция по установке FFmpeg:\n1. Скачайте FFmpeg с https://ffmpeg.org/download.html\n2. Распакуйте архив в папку C:\\ffmpeg\n3. Добавьте C:\\ffmpeg\\bin в переменную PATH\n4. Перезапустите бота"
            else:
                return False, "Обработка аудио недоступна. Установите pydub."
            
            # Распознаем речь
            try:
                logger.info("Starting speech recognition...")
                if language == "auto":
                    text = self.recognizer.recognize_google(audio_data)
                else:
                    text = self.recognizer.recognize_google(audio_data, language=language)
                
                if text and text.strip():
                    logger.info(f"Successfully recognized speech: {text[:50]}...")
                    return True, text.strip()
                else:
                    logger.warning("Speech recognition returned empty result")
                    return False, "Не удалось распознать речь. Попробуйте говорить четче."
                    
            except Exception as recognition_error:
                logger.error(f"Speech recognition failed: {recognition_error}")
                error_msg = str(recognition_error).lower()
                
                if "network" in error_msg or "connection" in error_msg:
                    return False, "Ошибка сети при распознавании речи. Проверьте интернет-соединение."
                elif "audio" in error_msg or "source" in error_msg:
                    return False, "Ошибка обработки аудио. Попробуйте записать сообщение заново."
                else:
                    return False, f"Ошибка распознавания речи: {str(recognition_error)}"
                
        except Exception as e:
            logger.error(f"Error processing voice message: {e}")
            return False, f"Ошибка при обработке голосового сообщения: {str(e)}"
        
        finally:
            # Очищаем временные файлы
            try:
                if temp_file_path and os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                    logger.info(f"Cleaned up temporary file: {temp_file_path}")
            except Exception as cleanup_error:
                logger.warning(f"Error cleaning up temporary files: {cleanup_error}")
    
    async def text_to_speech(self, text: str, language: str = "ru") -> Optional[bytes]:
        """
        Преобразует текст в голос
        
        Args:
            text: Текст для озвучивания
            language: Язык озвучивания
        
        Returns:
            bytes: Аудиофайл или None
        """
        import logging
        logging.info(f"Converting text to speech: {text[:50]}..., language: {language}")
        
        if not self.voice_available:
            logging.warning("TTS not available")
            return None
        
        # Очищаем текст от markdown разметки
        cleaned_text = self.clean_text_for_tts(text)
        
        if not cleaned_text.strip():
            logging.warning("Text is empty after cleaning")
            return None
        
        temp_file_path = None
        
        try:
            from gtts import gTTS
            
            # Создаем временный файл для аудио
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_file:
                temp_file_path = temp_file.name
            
            # Генерируем речь через gTTS с очищенным текстом
            tts = gTTS(text=cleaned_text, lang=language, slow=False)
            tts.save(temp_file_path)
            
            # Читаем файл и возвращаем байты
            with open(temp_file_path, 'rb') as audio_file:
                audio_data = audio_file.read()
            
            logger.info(f"Successfully generated TTS for cleaned text: {cleaned_text[:50]}...")
            return audio_data
                
        except ImportError:
            logger.warning("gTTS not available for text-to-speech")
            return None
        except Exception as e:
            logger.error(f"Error in text-to-speech: {e}")
            return None
        finally:
            # Очищаем временный файл
            try:
                if temp_file_path and os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                    logger.info(f"Cleaned up TTS temporary file: {temp_file_path}")
            except Exception as cleanup_error:
                logger.warning(f"Error cleaning up TTS temporary file: {cleanup_error}")
    
    def is_available(self) -> bool:
        """Проверяет доступность голосовых функций"""
        import logging
        logging.info(f"Voice integration availability check: {self.voice_available}")
        return self.voice_available
    
    def get_supported_languages(self) -> Dict[str, str]:
        """Возвращает список поддерживаемых языков"""
        import logging
        languages = {
            "ru": "Русский",
            "en": "English",
            "de": "Deutsch",
            "fr": "Français",
            "es": "Español",
            "it": "Italiano",
            "pt": "Português",
            "ja": "日本語",
            "ko": "한국어",
            "zh": "中文"
        }
        logging.info(f"Supported languages: {list(languages.keys())}")
        return languages
    
    async def test_voice_functionality(self) -> Dict[str, Any]:
        """Тестирует голосовые функции"""
        import logging
        logging.info("Testing voice functionality")
        
        if not self.voice_available:
            logging.warning("Voice functions not available for testing")
            return {
                "status": "unavailable",
                "message": "Голосовые функции недоступны"
            }
        
        try:
            # Тест TTS
            test_text = "Тест голосовых функций"
            logging.info(f"Testing TTS with text: {test_text}")
            audio_data = await self.text_to_speech(test_text, "ru")
            
            if audio_data:
                logging.info("Voice functionality test passed")
                return {
                    "status": "working",
                    "message": "Голосовые функции работают корректно",
                    "tts_test": "passed",
                    "stt_test": "available"
                }
            else:
                logging.warning("TTS test failed, but STT available")
                return {
                    "status": "partial",
                    "message": "TTS недоступен, но STT доступен",
                    "tts_test": "failed",
                    "stt_test": "available"
                }
                
        except Exception as e:
            logging.error(f"Voice functionality test failed: {e}")
            return {
                "status": "error",
                "message": f"Ошибка тестирования: {str(e)}",
                "tts_test": "failed",
                "stt_test": "unknown"
            }
