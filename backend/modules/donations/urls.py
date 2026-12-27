from django.urls import path

from modules.donations import staff_views, views

urlpatterns = [
    path("public/needs", views.NeedsView.as_view()),
    path("public/pledges", views.PledgesView.as_view()),
    path("donations", staff_views.DonationsView.as_view()),
    path("donations/purchases", staff_views.PurchasesView.as_view()),
    path("donations/goods", staff_views.GoodsView.as_view()),
    path("public/gifts", views.GiftsView.as_view()),
    path("public/receipts/<str:number>", views.ReceiptView.as_view()),
]
