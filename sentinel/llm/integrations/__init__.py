"""LLM framework integrations for automatic monitoring."""

from sentinel.llm.integrations.langchain import (
    SentinelLangChainCallback,
    create_langchain_callback,
)
from sentinel.llm.integrations.llamaindex import (
    SentinelLlamaIndexCallback,
    create_llamaindex_callback,
)
from sentinel.llm.integrations.openai import (
    SentinelOpenAIWrapper,
    wrap_openai_client,
)

__all__ = [
    "SentinelLangChainCallback",
    "create_langchain_callback",
    "SentinelLlamaIndexCallback",
    "create_llamaindex_callback",
    "SentinelOpenAIWrapper",
    "wrap_openai_client",
]
