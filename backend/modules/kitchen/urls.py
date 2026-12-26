from datetime import date

from django.urls import path, register_converter

from modules.kitchen import views


class DateConverter:
    regex = r"\d{4}-\d{2}-\d{2}"

    def to_python(self, value: str) -> date:
        return date.fromisoformat(value)  # A ValueError means that no such page exists.

    def to_url(self, value: date) -> str:
        return value.isoformat()


register_converter(DateConverter, "date")

urlpatterns = [
    path("sites/<slug:slug>/kitchen", views.KitchenView.as_view()),
    path("sites/<slug:slug>/meal-plans/<date:day>", views.MealPlanView.as_view()),
    path("sites/<slug:slug>/deliveries", views.DeliveriesView.as_view()),
    path("sites/<slug:slug>/stock-counts", views.StockCountsView.as_view()),
    path("deliveries/<uuid:delivery_id>/take-back", views.TakeBackView.as_view()),
]
