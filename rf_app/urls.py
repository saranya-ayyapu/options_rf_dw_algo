from django.urls import path
from . import views

urlpatterns = [
  path('', views.configuration_view, name='dashboard'),
  path('ohlc-data/',views.ohlc_data_view, name='ohlc-data'),
  path('mtm-rf/',views.mtm_and_rf_view,name='mtm-rf'),
  path('order-history/',views.order_history_view,name='order-history'),
]