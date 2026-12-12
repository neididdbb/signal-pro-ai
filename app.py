
import os
import requests
from flask import Flask, request

app = Flask(__name__)

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
API = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else None

usuarios = {}

def enviar(chat_id, texto, teclado=None):
    datos = {"chat_id": chat_id, "text": texto}
    if teclado:
        datos["reply_markup"] = teclado
    requests.post(f"{API}/sendMessage", json=datos, timeout=15)

def menu():
    return {
        "keyboard": [
            ["₿ Bitcoin", "EUR/USD"],
            ["GBP/USD", "ORO"],
            ["Comenzar análisis"]
        ],
        "resize_keyboard": True
    }

@app.route("/", methods=["GET"])
def inicio():
    return "SIGNAL PRO AI funcionando"

@app.route("/webhook", methods=["POST"])
def webhook():
    datos = request.get_json(silent=True) or {}
    mensaje = datos.get("message", {})
    chat = mensaje.get("chat", {}).get("id")
    texto = mensaje.get("text", "")

    if not chat or not API:
        return {"ok": True}

    if texto in ["/start", "/comenzar", "Comenzar análisis"]:
        enviar(chat, "🤖 SIGNAL PRO AI\n\nSelecciona el mercado:", menu())
    elif texto in ["₿ Bitcoin", "EUR/USD", "GBP/USD", "ORO"]:
        usuarios[chat] = texto
        enviar(chat, f"Mercado seleccionado: {texto}\n\nPulsa Comenzar análisis para continuar.", menu())
    else:
        enviar(chat, "Selecciona un mercado en el menú.", menu())

    return {"ok": True}

