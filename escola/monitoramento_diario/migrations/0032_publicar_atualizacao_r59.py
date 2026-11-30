from django.db import migrations
VERSAO='2026.11.27-r59'
TITULO='Monitoramento detalhado da segunda planilha'
TEXTO=('GerEdu R59: painel para analisar o CSV adicional do Diário Eletrônico. Registra cada importação e suas linhas, status de vínculo e de notificação interna, professores sem cadastro e nomes ambíguos bloqueados, filtros por professor/turno/turma/nível/status, histórico e exportação CSV. A importação não envia e-mail; status internos são diferenciados de envio de e-mail. Professores sem cadastro permanecem no monitoramento histórico.')
def publicar(apps,schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema'); Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete(); obj.titulo,obj.texto,obj.ativo=TITULO,TEXTO,True; obj.save()
def retirar(apps,schema_editor): apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()
class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0031_monitoramento_csv_historico_r59'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
