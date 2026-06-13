from abc import ABC, abstractmethod

class BaseLLMAdapter(ABC):
    @abstractmethod
    def convert_tools(self, mcp_tools):
        pass

    @abstractmethod
    def invoke(self, messages, tools):
        pass