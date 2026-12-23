from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("documents/", views.documents, name="documents"),
    path("documents/<int:pk>/", views.document_detail, name="document-detail"),
    path("search/", views.search, name="search"),
]
