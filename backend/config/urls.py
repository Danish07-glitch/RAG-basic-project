from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("rag.urls")),
]

if settings.DEBUG:
    # Lets the React app open an uploaded PDF at a given page (/media/pdfs/file.pdf#page=4).
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
