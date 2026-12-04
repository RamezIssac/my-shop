from my_shop.client_ip import client_ip


def client_ip_middleware(get_response):
    """Set REMOTE_ADDR to the client behind the trusted proxies, for django-request's log."""

    def middleware(request):
        """Replace REMOTE_ADDR with the resolved client IP."""
        request.META["REMOTE_ADDR"] = client_ip(request)
        return get_response(request)

    return middleware
