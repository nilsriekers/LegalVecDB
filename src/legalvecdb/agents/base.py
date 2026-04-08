"""
Base OpenRouter client for LLM agents.

Provides a unified interface to OpenRouter's LLM API with structured output support.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, TypeVar

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

load_dotenv()

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class OpenRouterClient:
    """Client for OpenRouter API with structured JSON output.
    
    Uses the OpenAI SDK with a custom base URL for OpenRouter.
    """
    
    DEFAULT_MODEL = "openai/gpt-4o-mini"
    BASE_URL = "https://openrouter.ai/api/v1"
    
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.1,
        max_retries: int = 3,
    ):
        """Initialize the OpenRouter client.
        
        Args:
            api_key: OpenRouter API key. If None, reads from OPENROUTER_API_KEY env.
            model: Model identifier. If None, uses DEFAULT_MODEL.
            temperature: Sampling temperature (lower = more deterministic).
            max_retries: Number of retries on transient failures.
        """
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OpenRouter API key not provided. "
                "Set OPENROUTER_API_KEY environment variable or pass api_key."
            )
        
        self.model = model or os.getenv("OPENROUTER_MODEL", self.DEFAULT_MODEL)
        self.temperature = temperature
        self.max_retries = max_retries
        
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.BASE_URL,
        )
        
        logger.info(f"Initialized OpenRouter client with model: {self.model}")
    
    def complete(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 4096,
    ) -> str:
        """Get a text completion from the LLM.
        
        Args:
            prompt: User prompt.
            system_prompt: Optional system prompt.
            max_tokens: Maximum tokens in response.
            
        Returns:
            Generated text response.
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=max_tokens,
                )
                return response.choices[0].message.content or ""
                
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1}/{self.max_retries} failed: {e}")
                if attempt == self.max_retries - 1:
                    raise
        
        return ""
    
    def complete_json(
        self,
        prompt: str,
        response_model: type[T],
        system_prompt: str | None = None,
        max_tokens: int = 4096,
    ) -> T:
        """Get a structured JSON response parsed into a Pydantic model.
        
        Args:
            prompt: User prompt requesting JSON output.
            response_model: Pydantic model class to parse response into.
            system_prompt: Optional system prompt.
            max_tokens: Maximum tokens in response.
            
        Returns:
            Parsed Pydantic model instance.
        """
        # Append JSON instruction to prompt
        json_instruction = (
            "\n\nRespond with valid JSON only. "
            "Do not include markdown code blocks or any other text."
        )
        full_prompt = prompt + json_instruction
        
        response_text = self.complete(full_prompt, system_prompt, max_tokens)
        
        # Clean up response (remove markdown if present)
        response_text = self._clean_json_response(response_text)
        
        try:
            data = json.loads(response_text)
            return response_model.model_validate(data)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {e}")
            logger.debug(f"Response text: {response_text[:500]}")
            raise ValueError(f"LLM returned invalid JSON: {e}")
    
    def complete_json_list(
        self,
        prompt: str,
        item_model: type[T],
        system_prompt: str | None = None,
        max_tokens: int = 4096,
    ) -> list[T]:
        """Get a JSON array response parsed into a list of Pydantic models.
        
        Args:
            prompt: User prompt requesting JSON array output.
            item_model: Pydantic model class for array items.
            system_prompt: Optional system prompt.
            max_tokens: Maximum tokens in response.
            
        Returns:
            List of parsed Pydantic model instances.
        """
        json_instruction = (
            "\n\nRespond with a valid JSON array only. "
            "Do not include markdown code blocks or any other text."
        )
        full_prompt = prompt + json_instruction
        
        response_text = self.complete(full_prompt, system_prompt, max_tokens)
        response_text = self._clean_json_response(response_text)
        
        try:
            data = json.loads(response_text)
            if not isinstance(data, list):
                data = [data]  # Wrap single object in list
            return [item_model.model_validate(item) for item in data]
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON array: {e}")
            raise ValueError(f"LLM returned invalid JSON: {e}")
    
    def _clean_json_response(self, response: str) -> str:
        """Remove markdown code blocks and clean JSON response."""
        response = response.strip()
        
        # Remove markdown code blocks
        if response.startswith("```"):
            lines = response.split("\n")
            # Remove first and last lines if they're code block markers
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            response = "\n".join(lines)
        
        return response.strip()
