#!/usr/bin/env python3
"""
Очистка модульных директорий
"""

import os
import shutil

def cleanup_directories():
    """Удаление модульных директорий"""
    print("🧹 Очистка модульных директорий...")
    
    directories_to_remove = [
        "handlers",
        "keyboards", 
        "messages",
        "utils"
    ]
    
    for directory in directories_to_remove:
        if os.path.exists(directory):
            try:
                shutil.rmtree(directory)
                print(f"✅ Удалена директория: {directory}")
            except Exception as e:
                print(f"❌ Ошибка при удалении {directory}: {e}")
        else:
            print(f"ℹ️ Директория {directory} не существует")
    
    print("🎉 Очистка завершена!")

if __name__ == "__main__":
    cleanup_directories()

