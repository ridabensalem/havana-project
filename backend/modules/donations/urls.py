from django.urls import path

from modules.donations import views

urlpatterns = [
    path("public/needs", views.NeedsView.as_view()),
    path("public/pledges", views.PledgesView.as_view()),
    path("public/receipts/<str:number>", views.ReceiptView.as_view()),
]
