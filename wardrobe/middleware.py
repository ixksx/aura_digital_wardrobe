from django.shortcuts import redirect


class AdminAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/admin/'):
            user = request.user
            if not (user.is_authenticated and (user.is_staff or user.is_superuser)):
                referer = request.META.get('HTTP_REFERER')
                # Защита от зацикливания, если referer тоже ведёт на /admin/
                if referer and '/admin/' not in referer:
                    return redirect(referer)
                return redirect('/')

        return self.get_response(request)