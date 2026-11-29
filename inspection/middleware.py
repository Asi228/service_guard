import logging
import time


logger = logging.getLogger("inspection.request")


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started_at = time.perf_counter()
        response = self.get_response(request)
        duration_ms = (time.perf_counter() - started_at) * 1000
        response["X-Request-Duration-ms"] = f"{duration_ms:.2f}"
        logger.info(
            "%s %s -> %s in %.2f ms",
            request.method,
            request.get_full_path(),
            response.status_code,
            duration_ms,
        )
        return response
