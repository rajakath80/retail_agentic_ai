# llm_utils.py

import logging
from typing import List

from langchain_core.callbacks.manager import CallbackManager
from langchain_core.callbacks.base import BaseCallbackHandler
from langchain_google_genai import ChatGoogleGenerativeAI

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# ─── Callback Handler for Streaming LLM Tokens ─────────────────────────────────
class TokenCollectorHandler(BaseCallbackHandler):
    """
    A simple LangChain callback handler that collects each streamed token into a list.
    """

    def __init__(self, collector: List[str]) -> None:
        super().__init__()
        self.collector = collector

    @property
    def ignore_llm(self) -> bool:
        return False

    @property
    def raise_error(self) -> bool:
        return False

    async def on_llm_new_token(self, token: str, **kwargs) -> None:
        self.collector.append(token)


# ─── Instantiate a Streaming‐Capable LLM with Callback Manager ─────────────────
_token_buffer: List[str] = []
_handler = TokenCollectorHandler(_token_buffer)
_callback_manager = CallbackManager([_handler])

# Replace "gemini-2.5-flash-preview-05-20" with your actual model name if different
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash-preview-05-20",
    disable_streaming=False,
    callbacks=_callback_manager
)

# Expose token buffer and llm for other modules to import
__all__ = ["llm", "_token_buffer"]
