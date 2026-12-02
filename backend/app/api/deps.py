"""Shared route dependencies."""

from typing import Annotated

from fastapi import Depends

from app.services.ai_container import AIServices, get_ai_services

AI = Annotated[AIServices, Depends(get_ai_services)]
