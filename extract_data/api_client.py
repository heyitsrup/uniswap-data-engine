"""
API Client for Codex GraphQL API (formerly Defined.fi)
Handles all HTTP requests and GraphQL queries
"""

import requests
from typing import Dict, Optional


class CodexClient:
    """Low-level API client for Codex GraphQL endpoint"""
    
    def __init__(self, api_key: str, base_url: str = "https://graph.codex.io/graphql"):
        """
        Initialize API client
        
        Args:
            api_key: Codex API key
            base_url: GraphQL endpoint URL
        """
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": api_key
        }
    
    def execute_query(self, query: str, variables: Optional[Dict] = None) -> Optional[Dict]:
        """
        Execute a GraphQL query
        
        Args:
            query: GraphQL query string
            variables: Query variables dictionary
            
        Returns:
            Response JSON or None on failure
        """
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