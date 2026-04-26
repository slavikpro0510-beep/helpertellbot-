from flask import Flask
from threading import Thread
import os
import asyncio

app = Flask(__name__)

@app.route('/')
def home():
    return "🤖 Helpertellbot is running!"

def run_bot():
    """Запуск бота в отдельном потоке"""
    import bot
    asyncio.run(bot.main())

if __name__ == "__main__":
    # Запускаем бота в фоне
    thread = Thread(target=run_bot)
    thread.start()
    
    # Запускаем Flask-сервер
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)