"""
Translation services using Google Translator.
"""

import logging
from deep_translator import GoogleTranslator

logger = logging.getLogger(__name__)


class TranslationService:
    """Handles text translation between languages."""

    def __init__(self, supported_languages):
        """
        Initialize translation service.

        Args:
            supported_languages: Dictionary of supported language codes
        """
        self.supported_languages = supported_languages

    def translate(self, text, source_lang="auto", target_lang="en"):
        """
        Translate text from source language to target language.

        Args:
            text: Text to translate
            source_lang: Source language code (default: 'auto')
            target_lang: Target language code (default: 'en')

        Returns:
            str: Translated text, or original text if translation fails
        """
        try:
            if not text or text.strip() == "":
                return ""

            # Skip translation if source and target are the same
            if source_lang == target_lang and source_lang != "auto":
                return text

            translator = GoogleTranslator(source=source_lang, target=target_lang)
            return translator.translate(text)

        except Exception as e:
            logger.error(f"Translation error: {str(e)}")
            return text  # Return original text if translation fails

    def get_exit_words(self, lang_code):
        """
        Get exit command words for a specific language.

        Args:
            lang_code: Language code

        Returns:
            list: Exit words in that language
        """
        exit_words = {
            "en": ["exit", "quit"],
            "hi": ["बाहर निकलें", "छोड़ें"],
            "fr": ["sortir", "quitter"],
            "es": ["salir", "salida"],
            "de": ["verlassen", "beenden"],
        }

        # Include English words for robustness
        base_exit = ["exit", "quit"]
        translated_exit = exit_words.get(lang_code, [])
        return list(set(base_exit + translated_exit))
