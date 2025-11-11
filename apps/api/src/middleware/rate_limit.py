"""
Rate limiting middleware for API endpoints.
"""

import time
from collections import defaultdict
from typing import Callable

from fastapi import HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Simple in-memory rate limiting middleware.
    
    Note: For production use with multiple Lambda instances, 
    consider using AWS Lambda Powertools rate limiting with DynamoDB,
    or API Gateway usage plans.
    """

    def __init__(self, app, requests_per_second: int = 10, requests_per_hour: int = 1000):
        super().__init__(app)
        self.requests_per_second = requests_per_second
        self.requests_per_hour = requests_per_hour
        
        # Storage for rate limit tracking
        # Key: (ip_address, time_window)
        self.second_requests = defaultdict(list)
        self.hour_requests = defaultdict(list)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with rate limiting."""
        # Only apply rate limiting to search endpoints
        if not request.url.path.startswith("/search"):
            return await call_next(request)
        
        # Get client identifier (IP address)
        client_ip = request.client.host if request.client else "unknown"
        
        current_time = time.time()
        
        # Check rate limits
        if not self._check_rate_limit(
            client_ip, current_time, self.second_requests, self.requests_per_second, 1
        ):
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded: {self.requests_per_second} requests per second",
            )
        
        if not self._check_rate_limit(
            client_ip, current_time, self.hour_requests, self.requests_per_hour, 3600
        ):
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded: {self.requests_per_hour} requests per hour",
            )
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers to response
        response.headers["X-RateLimit-Limit-Second"] = str(self.requests_per_second)
        response.headers["X-RateLimit-Limit-Hour"] = str(self.requests_per_hour)
        
        return response

    def _check_rate_limit(
        self,
        client_ip: str,
        current_time: float,
        storage: dict,
        limit: int,
        window_seconds: int,
    ) -> bool:
        """
        Check if request is within rate limit.
        
        Args:
            client_ip: Client identifier
            current_time: Current timestamp
            storage: Storage dict for this time window
            limit: Maximum requests allowed
            window_seconds: Time window in seconds
            
        Returns:
            True if request is allowed, False if rate limit exceeded
        """
        # Remove old entries outside the time window
        window_start = current_time - window_seconds
        storage[client_ip] = [
            timestamp for timestamp in storage[client_ip] if timestamp > window_start
        ]
        
        # Check if under limit
        if len(storage[client_ip]) >= limit:
            return False
        
        # Add current request
        storage[client_ip].append(current_time)
        return True
