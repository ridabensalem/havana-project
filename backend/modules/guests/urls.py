from django.urls import path

from modules.guests import views

urlpatterns = [path("merges/<uuid:merge_id>", views.MergeView.as_view())]
