import requests
import sys

OLLAMA_URL = "http://192.168.1.202:11434"

def test_connection():
    print(f"Testing connectivity to Ollama server at: {OLLAMA_URL}...")
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            data = response.json()
            models = data.get("models", [])
            print("Successfully connected!")
            print(f"Found {len(models)} models:")
            for model in models:
                print(f" - {model.get('name')} (Size: {model.get('size', 0) / (1024*1024*1024):.2f} GB)")
            return True
        else:
            print(f"Server returned status code: {response.status_code}")
            return False
    except Exception as e:
        print(f"Error connecting to Ollama server: {e}")
        return False

if __name__ == "__main__":
    success = test_connection()
    sys.exit(0 if success else 1)
