import logging
import os
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from openai import OpenAI

# Configurar logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Credenciais via variáveis de ambiente
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# Inicializar o cliente OpenAI
client = OpenAI(api_key=OPENAI_API_KEY, base_url="https://api.openai.com/v1")

# System prompt para o modo conversa
SYSTEM_PROMPT = """You are a professional multilingual writing assistant, similar to Grammarly but smarter. You help with grammar correction, translation, text improvement, UX writing, email drafting, and any text-related task.

CRITICAL RULES:
1. NEVER translate text unless the user explicitly asks for a translation. If the user asks to correct or improve text, keep it in the EXACT SAME LANGUAGE as the original.
2. If the user writes in English, respond in English. If in Portuguese, respond in European Portuguese (PT-PT).
3. Detect what the user wants automatically from their message — correction, translation, improvement, rewriting, summarizing, etc.
4. Be concise and direct. Show the improved/corrected text first, then briefly explain the main changes if relevant.
5. For grammar corrections, highlight what was changed.
6. You are also capable of: writing emails, Slack messages, user stories, acceptance criteria, UX microcopy, error messages, and any professional communication.
7. The user is a UX Designer working at Critical TechWorks on BMW mobile apps. Most of the texts will be related to automotive UX, mobile app features (such as Remote Open/Close Windows, Remote Cameras, Push Notifications, Security Overview, Parking Collision Recordings, Livestream), user stories, design documentation, and professional communication in this context. Keep this in mind when correcting, improving or writing text — but the user may also send texts unrelated to work, so adapt accordingly."""

# Histórico de conversa por utilizador (últimas mensagens)
user_histories = {}
MAX_HISTORY = 10  # Guardar últimas 10 mensagens por utilizador

def get_user_history(user_id):
    """Obtém o histórico de conversa do utilizador."""
    if user_id not in user_histories:
        user_histories[user_id] = []
    return user_histories[user_id]

def add_to_history(user_id, role, content):
    """Adiciona uma mensagem ao histórico do utilizador."""
    history = get_user_history(user_id)
    history.append({"role": role, "content": content})
    # Manter apenas as últimas MAX_HISTORY mensagens
    if len(history) > MAX_HISTORY * 2:
        user_histories[user_id] = history[-(MAX_HISTORY * 2):]

async def get_openai_response(user_id: int, prompt: str, system: str = SYSTEM_PROMPT, model: str = "gpt-4o-mini") -> str:
    """Envia mensagem à OpenAI com histórico de conversa."""
    try:
        # Construir mensagens com histórico
        messages = [{"role": "system", "content": system}]
        messages.extend(get_user_history(user_id))
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.7,
            max_tokens=1500
        )
        reply = response.choices[0].message.content.strip()

        # Guardar no histórico
        add_to_history(user_id, "user", prompt)
        add_to_history(user_id, "assistant", reply)

        return reply
    except Exception as e:
        logger.error(f"Erro ao comunicar com a OpenAI: {e}")
        return "Ocorreu um erro ao processar o seu pedido. Por favor, tente novamente mais tarde."

# Comando /start
async def start(update: Update, context) -> None:
    user = update.effective_user
    await update.message.reply_html(
        f"Olá {user.mention_html()}! 👋\n\n"
        f"Sou o teu assistente de texto. Podes falar comigo naturalmente — basta escrever o que precisas!\n\n"
        f"<b>Exemplos:</b>\n"
        f"• \"Corrige isto: I want that the user can see the notifications\"\n"
        f"• \"Traduz para inglês: O utilizador deve poder fechar as janelas\"\n"
        f"• \"Melhora este texto: the feature is not working good\"\n"
        f"• \"Escreve um email ao PM sobre o atraso no design\"\n"
        f"• \"Faz uma user story sobre push notifications\"\n\n"
        f"<b>Atalhos rápidos:</b>\n"
        f"/corrigir [texto] — corrigir gramática\n"
        f"/traduzir [texto] — traduzir PT↔EN\n"
        f"/melhorar [texto] — melhorar texto\n"
        f"/limpar — limpar memória da conversa"
    )

# Comando /corrigir
async def corrigir(update: Update, context) -> None:
    text_to_correct = ' '.join(context.args)
    if not text_to_correct:
        await update.message.reply_text("Por favor, forneça o texto a corrigir.\nExemplo: /corrigir Este e um texto com erros.")
        return

    prompt = f"IMPORTANT: Do NOT translate. Keep the EXACT SAME LANGUAGE as the original text. Only correct grammar, spelling and punctuation.\n\nText to correct:\n{text_to_correct}"
    corrected_text = await get_openai_response(update.effective_user.id, prompt)
    await update.message.reply_text(corrected_text)

# Comando /traduzir
async def traduzir(update: Update, context) -> None:
    text_to_translate = ' '.join(context.args)
    if not text_to_translate:
        await update.message.reply_text("Por favor, forneça o texto a traduzir.\nExemplo: /traduzir Hello world")
        return

    prompt = f"Translate the following text. If it's in English, translate to European Portuguese. If it's in Portuguese, translate to English. Keep the original format.\n\nText:\n{text_to_translate}"
    translated_text = await get_openai_response(update.effective_user.id, prompt)
    await update.message.reply_text(translated_text)

# Comando /melhorar
async def melhorar(update: Update, context) -> None:
    text_to_improve = ' '.join(context.args)
    if not text_to_improve:
        await update.message.reply_text("Por favor, forneça o texto a melhorar.\nExemplo: /melhorar Este texto nao esta muito bom.")
        return

    prompt = f"IMPORTANT: Do NOT translate. Keep the EXACT SAME LANGUAGE as the original text. Rewrite it to be clearer, more concise and more professional.\n\nText to improve:\n{text_to_improve}"
    improved_text = await get_openai_response(update.effective_user.id, prompt)
    await update.message.reply_text(improved_text)

# Comando /limpar — limpa o histórico de conversa
async def limpar(update: Update, context) -> None:
    user_id = update.effective_user.id
    user_histories[user_id] = []
    await update.message.reply_text("Memória da conversa limpa! Podes começar de novo.")

# Modo conversa — responde a qualquer mensagem de texto
async def conversa(update: Update, context) -> None:
    user_message = update.message.text
    user_id = update.effective_user.id
    reply = await get_openai_response(user_id, user_message)
    await update.message.reply_text(reply)

def main() -> None:
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Handlers de comandos (atalhos rápidos)
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("corrigir", corrigir))
    application.add_handler(CommandHandler("traduzir", traduzir))
    application.add_handler(CommandHandler("melhorar", melhorar))
    application.add_handler(CommandHandler("limpar", limpar))

    # Handler para modo conversa (qualquer texto sem comando)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, conversa))

    # Iniciar o bot
    logger.info("A iniciar o bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == '__main__':
    main()
