from rest_framework.throttling import SimpleRateThrottle


class ScopedClientThrottle(SimpleRateThrottle):
    """Rate throttle keyed by authenticated user ID or client IP."""

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = f"user:{request.user.pk}"
        else:
            ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class AuthRateThrottle(ScopedClientThrottle):
    scope = "auth"


class CheckoutRateThrottle(ScopedClientThrottle):
    scope = "checkout"


class ReviewRateThrottle(ScopedClientThrottle):
    scope = "review"

