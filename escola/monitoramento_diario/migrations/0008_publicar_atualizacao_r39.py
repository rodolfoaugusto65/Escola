from django.db import migrations

VERSAO='2026.11.26-r39'
TITULO='Chat na barra superior e monitoramento por abas'
TEXTO='O GerEdu R39 traz novas melhorias de navegação e monitoramento.\n\nChat: acesso junto à barra superior; janela flutuante pode ser arrastada no desktop, minimizada, maximizada/restaurada e fechada. Em celulares, a janela adapta-se à tela. O posicionamento evita sobreposição com o Duende.\n\nMonitoramento: a tela da coordenação foi dividida em três abas: Dashboard (inicial), Professores e Registros/Filtros. Os painéis individuais de todos os professores ficam reunidos em uma única aba. O Dashboard apresenta indicadores resumidos e percentual calculado de atribuições com lançamento indicado.\n\nPreservação: rotas e funcionalidades anteriores mantidas. Faça backup, atualize os arquivos e execute as migrações.'

def publicar(apps, schema_editor):
    Comunicado=apps.get_model('busca_ativa','ComunicadoSistema')
    Leituras=apps.get_model('busca_ativa','LeituraComunicado')
    obj,created=Comunicado.objects.get_or_create(versao=VERSAO,defaults={'titulo':TITULO,'texto':TEXTO,'ativo':True})
    if not created and (obj.titulo!=TITULO or obj.texto!=TEXTO or not obj.ativo):
        Leituras.objects.filter(comunicado=obj).delete()
        obj.titulo=TITULO; obj.texto=TEXTO; obj.ativo=True; obj.save()

def retirar(apps, schema_editor):
    apps.get_model('busca_ativa','ComunicadoSistema').objects.filter(versao=VERSAO).delete()

class Migration(migrations.Migration):
    dependencies=[('monitoramento_diario','0007_publicar_atualizacao_r38'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
