"""OpenAI LLM provider for development environments.

Wraps langchain_openai ChatOpenAI and OpenAIEmbeddings.
"""

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings


class OpenAILLMProvider:
    """OpenAI LLM provider for dev environments."""

    def __init__(self, config):
        """Initialize with provider configuration.

        Args:
            config: ProviderConfig with openai_api_key, openai_model, openai_embedding_model.
        """
        self.config = config

    def get_chat_model(self) -> BaseChatModel:
        """Return a ChatOpenAI instance."""
        return ChatOpenAI(
            model=self.config.openai_model,
            api_key=self.config.openai_api_key,
            temperature=0,
        )

    def get_embeddings(self) -> Embeddings:
        """Return an OpenAIEmbeddings instance."""
        return OpenAIEmbeddings(
            model=self.config.openai_embedding_model,
            api_key=self.config.openai_api_key,
        )
