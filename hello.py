
from langchain_openai import ChatOpenAI

from config import settings
API = settings.API_BASE
print(API)

llm = ChatOpenAI(
    model="Qwen/Qwen2-7B-Instruct",   # must match what vllm serves
    base_url="http://localhost:8000/v1",
    api_key="dummy",                       # vLLM ignores it unless you set --api-key
    temperature=0.7,
)

print(llm.invoke("Say hello in one sentence.").content)
# vllm serve Qwen/Qwen2-7B-Instruct --port 8000 --gpu-memory-utilization 0.3

# streamlit run test_streamlit.py   --server.port 8502   --server.headless true   --server.address 0.0.0.0   --server.enableCORS false   --server.enableXsrfProtection false
# https://github.com/Srik-Git-Share/ticket_classification_amd.git
