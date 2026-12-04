from dotenv import load_dotenv
load_dotenv()

from langchain_anthropic import ChatAnthropic
from tavily import TavilyClient
import os

llm = ChatAnthropic(model="claude-sonnet-4-5")
print("LLM:", llm.invoke("Say hello in 5 words").content)

tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
res = tavily.search("what is LangGraph", max_results=2)
print("Search:", [r["url"] for r in res["results"]])