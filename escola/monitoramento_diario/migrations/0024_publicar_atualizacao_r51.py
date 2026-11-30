from django.db import migrations
VERSAO='2026.11.26-r51'
TITULO='Matrículas fora da planilha e gerenciamento de e-mail'
TEXTO='GerEdu R51: o cadastro e a validação aceitam matrícula funcional que não conste na importação atual. Quando necessário, o professor é criado sem atribuições importadas, sem inventar lançamentos ou alertas. A coordenação agora pode configurar o SMTP no sistema (remetente, usuário, senha de aplicativo, host, porta e TLS); a senha é armazenada criptografada. Também foi incluído botão para disparar alerta coletivo aos professores aprovados, com auditoria individual dos envios.'

def publicar(apps,schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo,obj.texto,obj.ativo=TITULO,TEXTO,True
        obj.save()
def retirar(apps,schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()
class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0023_config_email_monitoramento'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
