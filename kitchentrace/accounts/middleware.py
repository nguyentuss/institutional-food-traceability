from kitchentrace.accounts.models import Membership


class MembershipMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.membership = None
        request.org = None
        if request.user.is_authenticated:
            m = Membership.objects.filter(user=request.user).select_related("org").first()
            if m:
                request.membership = m
                request.org = m.org
        return self.get_response(request)
