from django.utils.cache import add_never_cache_headers


class SinCacheAutenticadoMiddleware:
    """Las páginas vistas con sesión iniciada no se guardan en caché.

    Así, después de cerrar sesión, el botón "atrás" del navegador no muestra datos privados.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        usuario = getattr(request, 'user', None)
        if (usuario is not None and usuario.is_authenticated) or request.path.startswith('/externo/'):
            add_never_cache_headers(respuesta)
        return respuesta
