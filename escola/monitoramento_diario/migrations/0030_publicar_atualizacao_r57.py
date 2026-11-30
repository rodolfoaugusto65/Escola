from django.db import migrations
VERSAO='2026.11.27-r58'
TITULO='Correção de migração dos alertas adicionais do Diário Eletrônico'
TEXTO=('GerEdu R58: correção do model_name da constraint na migração de alertas adicionais do Diário Eletrônico, permitindo a aplicação da migração R57. ' 
       'Gera notificações individualizadas no painel do professor para campos ausentes, dias sem lançamento e informação de estudante elegível ao Pé de Meia. ' 
       'Faixas padrão: 7–14 dias informativo, 15–29 dias atenção e 30 dias ou mais urgente. Alertas idênticos são deduplicados.')
def publicar(apps,schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema'); Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete(); obj.titulo,obj.texto,obj.ativo=TITULO,TEXTO,True; obj.save()
def retirar(apps,schema_editor): apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()
class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0029_alerta_campos_diario_r57'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
