"""Azure OpenAI LLM provider for production environments.

Wraps langchain_openai AzureChatOpenAI and AzureOpenAIEmbeddings.
"""

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_openai import AzureChatOpenAI, AzureOpenAIEmbeddings


class AzureOpenAILLMProvider:
    """Azure OpenAI LLM provider for production environments."""

    def __init__(self, config):
        """Initialize with provider configuration.

        Args:
            config: ProviderConfig with azure_openai_endpoint, azure_openai_key,
                    azure_openai_deployment, azure_openai_embedding_deployment,
                    azure_openai_api_version.
        """
        self.config = config

    def get_chat_model(self) -> BaseChatModel:
        """Return an AzureChatOpenAI instance."""
        return AzureChatOpenAI(
            azure_endpoint=self.config.azure_openai_endpoint,
            api_key=self.config.azure_openai_key,
            azure_deployment=self.config.azure_openai_deployment,
            api_version=self.config.azure_openai_api_version,
            temperature=0,
        )

    def get_embeddings(self) -> Embeddings:
        """Return an AzureOpenAIEmbeddings instance."""
        return AzureOpenAIEmbeddings(
            azure_endpoint=self.config.azure_openai_endpoint,
            api_key=self.config.azure_openai_key,
            azure_deployment=self.config.azure_openai_embedding_deployment,
            api_version=self.config.azure_openai_api_version,
        )
