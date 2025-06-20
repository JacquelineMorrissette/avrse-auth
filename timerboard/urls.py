from django.urls import path, re_path

from . import views


app_name = 'timerboard'
urlpatterns = [
    path('', views.index, name="index"),
    re_path(r'^delete/([0-9]+)$', views.delete, name="delete"),
    re_path(r'edit/([0-9]+)$', views.edit, name="edit"),
    path('add/', views.add, name="add"),
    path('structure-calculator/', views.structure_calculator, name="structure_calculator")
]
