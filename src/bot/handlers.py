"""Telegram bot command and message handlers."""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from algerian_rag_bot.config import get_settings
from algerian_rag_bot.core.rag_engine import rag_engine
from algerian_rag_bot.models.user import User, PlanType
from algerian_rag_bot.utils.logger import get_logger
from algerian_rag_bot.utils.arabic_nlp import is_arabic_question

import time
from sqlalchemy.orm import Session
from algerian_rag_bot.models.user import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

logger = get_logger(__name__)
settings = get_settings()

# Database setup
engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)


def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class BotHandlers:
    """Telegram bot handlers."""
    
    # Disclaimer message (required by law)
    DISCLAIMER = """
⚠️ *إخلاء مسؤولية قانوني:*

هذا البوت يقدم *معلومات قانونية* استرشادية فقط، ولا يُعتبر بديلاً عن الاستشارة القانونية من محامٍ مرخص.

• المعلومات مستخرجة من الجريدة الرسمية الجزائرية
• قد تحتوي على أخطاء تقنية
• للقرارات المصيرية، استشر محامياً

بالضغط على "موافق"، تؤكد فهمك لهذه الشروط.
    """
    
    @staticmethod
    async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command."""
        user = update.effective_user
        
        # Save user to database
        db = next(get_db())
        db_user = db.query(User).filter(User.telegram_id == str(user.id)).first()
        
        if not db_user:
            db_user = User(
                telegram_id=str(user.id),
                username=user.username,
                full_name=user.full_name
            )
            db.add(db_user)
            db.commit()
            logger.info(f"New user registered: {user.id}")
        
        # Show disclaimer first time
        keyboard = [[InlineKeyboardButton("✅ موافق", callback_data="accept_disclaimer")]]
        
        await update.message.reply_text(
            BotHandlers.DISCLAIMER,
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    @staticmethod
    async def accept_disclaimer(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle disclaimer acceptance."""
        query = update.callback_query
        await query.answer()
        
        welcome_text = f"""
👋 أهلاً بك *{update.effective_user.first_name}* في 
*مساعد الوظيفة العمومية الجزائرية* 🇩🇿

📋 *ماذا يمكنني أن أفعل؟*
• الإجابة على أسئلتك حول قوانين الوظيفة العمومية
• البحث في النصوص القانونية (06-03، 90-11، إلخ)
• توضيح المادّة القانونية ذات الصلة

💡 *نصائح للاستخدام:*
• اكتب سؤالك بوضوح بالعربية
• مثال: "ما هي شروط الترقية في الوظيفة العمومية؟"
• مثال: "كم مدة الإجازة المرضية؟"

⚡ *خطتك:* {5 - db_user.queries_today}/5 استفسارات مجانية اليوم
        """
        
        keyboard = [
            [InlineKeyboardButton("⭐ الترقية إلى البرو", callback_data="upgrade")],
            [InlineKeyboardButton("📚 القوانين المتوفرة", callback_data="available_laws")],
            [InlineKeyboardButton("❓ مساعدة", callback_data="help")]
        ]
        
        await query.edit_message_text(
            welcome_text,
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    @staticmethod
    async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle user messages."""
        user = update.effective_user
        message_text = update.message.text
        
        # Get user from DB
        db = next(get_db())
        db_user = db.query(User).filter(User.telegram_id == str(user.id)).first()
        
        if not db_user:
            await update.message.reply_text("يرجى استخدام /start أولاً")
            return
        
        # Check if can query
        if not db_user.can_query():
            await BotHandlers.send_upgrade_prompt(update, db_user)
            return
        
        # Validate question
        if not is_arabic_question(message_text):
            await update.message.reply_text(
                "⚠️ يرجى كتابة سؤال قانوني واضح باللغة العربية.\n"
                "مثال: ما هي شروط التقاعد في الوظيفة العمومية؟"
            )
            return
        
        # Show typing indicator
        await update.message.chat.send_action(action="typing")
        
        # Process query
        start_time = time.time()
        try:
            result = await rag_engine.query(message_text)
            
            # Increment usage
            db_user.increment_query()
            db.commit()
            
            # Format response
            response = BotHandlers.format_response(result, db_user)
            
            await update.message.reply_text(
                response,
                parse_mode='Markdown',
                disable_web_page_preview=True
            )
            
            logger.info(f"Query processed in {time.time() - start_time:.2f}s for user {user.id}")
            
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            await update.message.reply_text(
                "⚠️ عذراً، حدث خطأ أثناء معالجة سؤالك. يرجى المحاولة مرة أخرى."
            )
    
    @staticmethod
    def format_response(result: dict, user: User) -> str:
        """Format RAG result for Telegram."""
        answer = result['answer']
        sources = result.get('sources', [])
        confidence = result.get('confidence', 0)
        
        # Truncate if too long
        if len(answer) > 3500:
            answer = answer[:3500] + "\n\n...(تم اختصار الإجابة)"
        
        text = f"📋 *الإجابة:*\n\n{answer}\n\n"
        
        if sources:
            text += "📚 *المصادر القانونية:*\n"
            for i, src in enumerate(sources[:3], 1):
                text += f"{i}. {src['law']}"
                if src.get('article'):
                    text += f" - مادة {src['article']}"
                text += f" (ثقة: {int(src['score']*100)}%)\n"
        
        text += f"\n✅ *درجة الثقة:* {int(confidence * 100)}%"
        text += f"\n📊 *استفساراتك اليوم:* {user.queries_today}/5"
        
        if user.plan == PlanType.FREE and user.queries_today >= 3:
            text += "\n\n💡 *تبقى لك استفساران فقط اليوم. الترقية للبرو تمنحك استفسارات غير محدودة!*"
        
        return text
    
    @staticmethod
    async def send_upgrade_prompt(update: Update, user: User):
        """Send upgrade subscription prompt."""
        keyboard = [
            [InlineKeyboardButton("⭐ الترقية إلى البرو - 1000 دج/شهر", callback_data="upgrade_pro")],
            [InlineKeyboardButton("💳 طرق الدفع", callback_data="payment_methods")]
        ]
        
        await update.message.reply_text(
            "⚠️ لقد استنفذت استفساراتك اليومية (5/5).\n\n"
            "الترقية إلى البرو تمنحك:\n"
            "• ✅ استفسارات غير محدودة\n"
            "• ⚡ رد فوري بدون انتظار\n"
            "• 🔔 تنبيهات بالقوانين الجديدة\n"
            "• 📄 تصدير الإجابات كـ PDF\n\n"
            "اضغط للترقية 👇",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    @staticmethod
    async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle button callbacks."""
        query = update.callback_query
        await query.answer()
        
        if query.data == "upgrade_pro":
            await BotHandlers.show_payment_info(update, context)
        elif query.data == "payment_methods":
            await BotHandlers.show_payment_methods(update, context)
        elif query.data == "available_laws":
            await BotHandlers.show_available_laws(update, context)
        elif query.data == "help":
            await BotHandlers.show_help(update, context)
    
    @staticmethod
    async def show_payment_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show payment information."""
        text = f"""
💳 *معلومات الدفع - اشتراك البرو*

السعر: *1000 دج / شهر*

*طريقة الدفع:*

1️⃣ *الحساب البريدي (CCP):*
   الرقم: `{settings.CCP_ACCOUNT}`
   الاسم: {settings.CCP_NAME}

2️⃣ *BaridiMob:*
   التحويل إلى: `{settings.BARIDIMOB_NUMBER}`

*خطوات التفعيل:*
1. قم بالدفع عبر CCP أو BaridiMob
2. احتفظ بصورة الوصل
3. أرسل صورة الوصل هنا مع كلمة "اشتراك"

⏱️ سيتم تفعيل اشتراكك خلال 24 ساعة بعد التحقق.
        """
        
        await update.callback_query.edit_message_text(
            text,
            parse_mode='Markdown'
        )
    
    @staticmethod
    async def show_payment_methods(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show all payment methods."""
        # Same as show_payment_info but focused on methods
        await BotHandlers.show_payment_info(update, context)
    
    @staticmethod
    async def show_available_laws(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show available laws in database."""
        text = """
📚 *القوانين المتوفرة حالياً:*

✅ القانون 06-03 - النظام الأساسي للوظيفة العمومية
✅ القانون 90-11 - التأديب
✅ القانون 83-12 - الضمان الاجتماعي
✅ المرسوم 06-03 - التطبيقي

*قريباً:*
⏳ القوانين الخاصة بالقطاعات (التربية، الصحة...)
⏳ الاتفاقيات الجماعية
⏳ اجتهادات مجلس الدولة
        """
        
        await update.callback_query.edit_message_text(
            text,
            parse_mode='Markdown'
        )
    
    @staticmethod
    async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show help information."""
        text = """
❓ *كيفية الاستخدام:*

*أمثلة على الأسئلة الجيدة:*
• ما هي شروط الترقية في الوظيفة العمومية؟
• كم مدة الإجازة المرضية؟
• ما هي إجراءات التأديب؟
• شروط التقاعد النسبي

*نصائح:*
• اكتب بالعربية الفصحى
• اذكر رقم المادة إذا عرفتها
• كن محدداً في سؤالك

*للدعم:* تواصل معنا عبر البريد
        """
        
        await update.callback_query.edit_message_text(text)