"""Provider configuration and factory.

Manages dual-deployment configuration:
- Dev: LlamaParse + Qdrant + OpenAI
- Prod: Azure Doc Intelligence + Azure AI Search + Azure OpenAI
"""

from typing import Literal

from pydantic_settings import BaseSettings


class ProviderConfig(BaseSettings):
    """Configuration for all providers, loaded from environment variables."""

    model_config = {"env_prefix": "", "env_file": ".env", "extra": "ignore"}

    # Provider selection
    parsing_provider: Literal["llamaparse", "azure_doc_intelligence"] = "llamaparse"
    vector_provider: Literal["qdrant", "azure_search"] = "qdrant"
    llm_provider: Literal["openai", "azure_openai"] = "openai"

    # Confidence threshold
    parsing_confidence_threshold: float = 0.85

    # LlamaParse (dev)
    llama_cloud_api_key: str = ""
    llama_parse_tier: str = "agentic"

    # Azure Doc Intelligence (prod)
    azure_doc_intel_endpoint: str = ""
    azure_doc_intel_key: str = ""

    # Qdrant (dev)
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "pe_documents"

    # Azure AI Search (prod)
    azure_search_endpoint: str = ""
    azure_search_key: str = ""
    azure_search_index: str = "pe-documents"

    # OpenAI (dev)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    # Azure OpenAI (prod)
    azure_openai_endpoint: str = ""
    azure_openai_key: str = ""
    azure_openai_deployment: str = "gpt-4o-mini"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_api_version: str = "2024-12-01-preview"

    # LangSmith
    langsmith_api_key: str = ""
    langsmith_project: str = "doc-intelligence-v3"

    # Storage
    upload_dir: str = "data/uploads"

    # Database
    database_url: str = "sqlite+aiosqlite:///data/doc_intel.db"


class ProviderFactory:
    """Factory for creating provider instances based on configuration."""

    def __init__(self, config: ProviderConfig):
        self.config = config

    def get_parser(self):
        """Create the configured document parsing provider."""
        if self.config.parsing_provider == "llamaparse":
            from .parsing.llamaparse import LlamaParseProvider
            return LlamaParseProvider(self.config)
        else:
            from .parsing.azure_doc_intel import AzureDocIntelProvider
            return AzureDocIntelProvider(self.config)

    def get_vector_store(self):
        """Create the configured vector search provider."""
        if self.config.vector_provider == "qdrant":
            from .vector.qdrant import QdrantProvider
            return QdrantProvider(self.config)
        else:
            from .vector.azure_search import AzureSearchProvider
            return AzureSearchProvider(self.config)

    def get_llm(self):
        """Create the configured LLM chat model."""
        if self.config.llm_provider == "openai":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model=self.config.openai_model,
                api_key=self.config.openai_api_key,
                temperature=0,
            )
        else:
            from langchain_openai import AzureChatOpenAI
            return AzureChatOpenAI(
                azure_endpoint=self.config.azure_openai_endpoint,
                api_key=self.config.azure_openai_key,
                azure_deployment=self.config.azure_openai_deployment,
                api_version=self.config.azure_openai_api_version,
                temperature=0,
            )

    def get_embeddings(self):
        """Create the configured embedding model."""
        if self.config.llm_provider == "openai":
            from langchain_openai import OpenAIEmbeddings
            return OpenAIEmbeddings(
                model=self.config.openai_embedding_model,
                api_key=self.config.openai_api_key,
            )
        else:
            from langchain_openai import AzureOpenAIEmbeddings
            return AzureOpenAIEmbeddings(
                azure_endpoint=self.config.azure_openai_endpoint,
                api_key=self.config.azure_openai_key,
                azure_deployment=self.config.azure_openai_embedding_deployment,
                api_version=self.config.azure_openai_api_version,
            )
