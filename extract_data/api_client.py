import requests
from typing import Dict, Optional

class CodexClient:
    def __init__(self, api_key: str, base_url: str = "https://graph.codex.io/graphql"):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": api_key
        }
    
    def execute_query(self, query: str, variables: Optional[Dict] = None) -> Optional[Dict]:
        payload = {
            "query": query,
            "variables": variables or {}
        }
        
        try:
            response = requests.post(
                self.base_url,
                json=payload,
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"API request failed: {e}")
            if hasattr(e.response, 'text'):
                print(f"Response text: {e.response.text}")
            return None