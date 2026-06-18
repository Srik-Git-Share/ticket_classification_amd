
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

Running the vllm: 
# vllm serve Qwen/Qwen2-7B-Instruct --port 8000 --gpu-memory-utilization 0.3


Running the backend: 
uvicorn app.api:app --port 8080 
Checking the backend working : curl http://localhost:8080/health
    
Running the frontend : 
streamlit run dashboard.py   --server.port 8502   --server.headless true   --server.address 0.0.0.0   --server.enableCORS false   --server.enableXsrfProtection false
we can see the streamlit at : https://notebooks.amd.com/jupyter-hack-team-3199-260616053642-784536a9/proxy/8502/
source hackathon_env/bin/activate 
# https://github.com/Srik-Git-Share/ticket_classification_amd.git
