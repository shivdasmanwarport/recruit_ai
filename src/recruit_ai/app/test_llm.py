
from recruit_ai.app.llm.client import get_chat_model

llm = get_chat_model()

print(llm.invoke([{"role": "user", "content": "Hello, world!"}]))