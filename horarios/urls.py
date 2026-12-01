from django.urls import path
from . import views
app_name='horarios'
urlpatterns=[
 path('',views.central,name='central'),
 path('meus/',views.meus,name='meus'),
 path('publicar/<int:pk>/',views.publicar,name='publicar'),
 path('vincular-pagina/',views.salvar_mapeamento,name='salvar_mapeamento'),
 path('vinculo/<int:pk>/desativar/',views.desativar_mapeamento,name='desativar_mapeamento'),
 path('pdf/<int:mapping_id>/',views.visualizar_pdf,name='pdf'),
]
