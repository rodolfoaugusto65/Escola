from django.contrib import admin
from .models import LoteFechamento, FichaEstudanteFechamento, DisciplinaFechamento, ConselhoFinal, DecisaoConselhoFinal, HistoricoDecisaoConselhoFinal
class DisciplinaInline(admin.TabularInline):
    model = DisciplinaFechamento
    extra = 0
@admin.register(LoteFechamento)
class LoteFechamentoAdmin(admin.ModelAdmin):
    list_display = ('turma','ano_letivo','nome_original','total_paginas','total_vinculados','total_divergencias','status','enviado_em')
    list_filter = ('ano_letivo','status','turma')
    search_fields = ('nome_original','turma__nome')
@admin.register(FichaEstudanteFechamento)
class FichaEstudanteFechamentoAdmin(admin.ModelAdmin):
    list_display = ('nome_extraido','matricula_extraida','lote','media_anual','frequencia_percentual','situacao_preliminar','revisado')
    list_filter = ('situacao_preliminar','revisado','lote__ano_letivo')
    search_fields = ('nome_extraido','matricula_extraida')
    inlines = [DisciplinaInline]
@admin.register(ConselhoFinal)
class ConselhoFinalAdmin(admin.ModelAdmin):
    list_display = ('turma','ano_letivo','data_conselho','status','finalizado_em')
    list_filter = ('ano_letivo','status')
admin.site.register(DecisaoConselhoFinal)

admin.site.register(HistoricoDecisaoConselhoFinal)
