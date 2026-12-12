import os
import logging
import requests
from flask import Flask, request

app = Flask(__name__)
app.logger.setLevel(logging.INFO)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BASE_URL = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else None
WEBHOOK_URL = "https://signal-pro-ai.onrender.com/webhook"
mercados = {}

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SignalProAI/1.0"})

def telegram(method, data=None):
    if not BASE_URL:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN en Render")
    response = SESSION.post(
        f"{BASE_URL}/{method}", json=data or {}, timeout=20
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API: {result}")
    return result

def enviar(chat_id, texto, teclado=None):
    datos = {"chat_id": chat_id, "text": texto}
    if teclado:
        datos["reply_markup"] = teclado
    telegram("sendMessage", datos)

def menu():
    return {
        "keyboard": [
            ["₿ Bitcoin", "EUR/USD"],
            ["GBP/USD", "ORO"],
            ["Comenzar análisis"]
        ],
        "resize_keyboard": True
    }

def obtener_cierres_kraken():
    respuesta = SESSION.get(
        "https://api.kraken.com/0/public/OHLC",
        params={"pair": "XBTUSD", "interval": 1},
        timeout=15
    )
    respuesta.raise_for_status()
    datos = respuesta.json()
    if datos.get("error"):
        raise RuntimeError(f"Kraken: {datos['error']}")
    resultados = datos.get("result", {})
    clave = next((k for k in resultados if k != "last"), None)
    if not clave:
        raise ValueError("Kraken no devolvió velas")
    velas = resultados[clave]
    # Kraken incluye al final la vela todavía abierta; se descarta.
    cierres = [float(v[4]) for v in velas[:-1]]
    if len(cierres) < 50:
        raise ValueError("Kraken devolvió pocas velas")
    return cierres, "Kraken"

def obtener_cierres_binance():
    respuesta = SESSION.get(
        "https://api.binance.com/api/v3/klines",
        params={"symbol": "BTCUSDT", "interval": "1m", "limit": 100},
        timeout=15
    )
    respuesta.raise_for_status()
    velas = respuesta.json()
    cierres = [float(v[4]) for v in velas[:-1]]
    if len(cierres) < 50:
        raise ValueError("Binance devolvió pocas velas")
    return cierres, "Binance"

def obtener_cierres():
    errores = []
    for fuente in (obtener_cierres_kraken, obtener_cierres_binance):
        try:
            return fuente()
        except Exception as exc:
            app.logger.warning("Fallo de fuente de precios: %s", exc)
            errores.append(str(exc))
    raise RuntimeError("No se pudo consultar ninguna fuente de precios")

def ema(valores, periodo):
    if len(valores) < periodo:
        raise ValueError("Datos insuficientes para EMA")
    resultado = []
    factor = 2 / (periodo + 1)
    actual = sum(valores[:periodo]) / periodo
    resultado.append(actual)
    for precio in valores[periodo:]:
        actual = precio * factor + actual * (1 - factor)
        resultado.append(actual)
    return resultado

def calcular_rsi(cierres, periodo=14):
    cambios = [cierres[i] - cierres[i - 1] for i in range(1, len(cierres))]
    ganancias = [max(x, 0) for x in cambios]
    perdidas = [max(-x, 0) for x in cambios]
    ganancia = sum(ganancias[:periodo]) / periodo
    perdida = sum(perdidas[:periodo]) / periodo
    for i in range(periodo, len(cambios)):
        ganancia = (ganancia * (periodo - 1) + ganancias[i]) / periodo
        perdida = (perdida * (periodo - 1) + perdidas[i]) / periodo
    if perdida == 0 and ganancia == 0:
        return 50.0
    if perdida == 0:
        return 100.0
    if ganancia == 0:
        return 0.0
    fuerza = ganancia / perdida
    return 100 - (100 / (1 + fuerza))

def analizar_bitcoin():
    cierres, fuente = obtener_cierres()
    rsi = calcular_rsi(cierres)
    ema12 = ema(cierres, 12)
    ema26 = ema(cierres, 26)
    macd = [
        rapida - lenta
        for rapida, lenta in zip(ema12[-len(ema26):], ema26)
    ]
    senal = ema(macd, 9)
    histograma = macd[-1] - senal[-1]

    if rsi < 35 and histograma > 0:
        decision = "🟢 COMPRA"
    elif rsi > 65 and histograma < 0:
        decision = "🔴 VENDE"
    else:
        decision = "🟡 ESPERAR"

    return (
        "🤖 SIGNAL PRO AI - BITCOIN\n\n"
        f"Precio BTC: ${cierres[-1]:,.2f} USD\n"
        f"Fuente: {fuente}\n"
        "Marco: 1 minuto (última vela cerrada)\n"
        f"RSI (14): {rsi:.2f}\n"
        f"MACD: {macd[-1]:.4f}\n"
        f"Histograma: {histograma:.4f}\n\n"
        f"Señal: {decision}\n\n"
        "Señal técnica indicativa, no garantiza resultados. "
        "El precio de Kraken/Binance puede diferir del OTC de Pocket Option."
    )

@app.route("/", methods=["GET"])
def inicio():
    return "SIGNAL PRO AI funcionando", 200

@app.route("/health", methods=["GET"])
def health():
    return {"ok": True, "telegram_configurado": bool(TOKEN)}, 200

@app.route("/webhook", methods=["POST"])
def webhook():
    datos = request.get_json(silent=True) or {}
    mensaje = datos.get("message", {})
    chat = mensaje.get("chat", {}).get("id")
    texto = (mensaje.get("text") or "").strip()
    if not chat:
        return {"ok": True}

    try:
        if texto in ["/start", "/comenzar"]:
            mercados.pop(chat, None)
            enviar(chat, "🤖 SIGNAL PRO AI\nSelecciona un mercado:", menu())
        elif texto in ["₿ Bitcoin", "EUR/USD", "GBP/USD", "ORO"]:
            mercados[chat] = texto
            enviar(
                chat,
                f"Mercado seleccionado: {texto}\n"
                "Pulsa «Comenzar análisis» para continuar.",
                menu()
            )
        elif texto == "Comenzar análisis":
            mercado = mercados.get(chat)
            if not mercado:
                enviar(chat, "Primero selecciona un mercado.", menu())
            elif mercado == "₿ Bitcoin":
                enviar(chat, "⏳ Consultando precios y calculando indicadores...", menu())
                try:
                    enviar(chat, analizar_bitcoin(), menu())
                except Exception:
                    app.logger.exception("Error al analizar Bitcoin")
                    enviar(
                        chat,
                        "No pude completar el análisis ahora. "
                        "Estoy registrando el error para corregirlo. Intenta otra vez más tarde.",
                        menu()
                    )
            else:
                enviar(
                    chat,
                    f"El análisis de {mercado} aún no está configurado. "
                    "Por ahora solo está disponible Bitcoin.",
                    menu()
                )
        else:
            enviar(chat, "Selecciona un mercado en el menú.", menu())
    except Exception:
        app.logger.exception("Error procesando mensaje de Telegram")
    return {"ok": True}

@app.route("/conectar", methods=["GET"])
def conectar():
    if not BASE_URL:
        return {"ok": False, "error": "Falta TELEGRAM_BOT_TOKEN en Render"}, 500
    return telegram("setWebhook", {"url": WEBHOOK_URL})
