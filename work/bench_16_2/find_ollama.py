import uvie
from uvie.adapters.models import ollama_adapter

print("uvie:", uvie.__file__)
print("ollama_adapter:", ollama_adapter.__file__)
import inspect

src = inspect.getsource(ollama_adapter)
print("lines:", len(src.splitlines()))
