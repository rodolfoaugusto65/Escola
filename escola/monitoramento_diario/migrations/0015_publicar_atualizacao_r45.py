from django.db import migrations

VERSAO='2026.11.26-r45'
TITULO='Chat organizado e correções de cadastro e fotos de perfil'
TEXTO='GerEdu R45: contatos do chat organizados com usuários online/ausentes primeiro, contatos que enviaram mensagens recentes em destaque e usuários offline restantes agrupados em seção recolhida. Coordenação pode revisar e corrigir os dados do pré-cadastro, incluindo matrícula funcional antes da aprovação e foto. Fotos de perfil agora são suportadas na conta de usuário, nos formulários de criação/edição e no perfil próprio; foto do pré-cadastro é transferida para a conta ao aprovar. Faça backup antes de atualizar.'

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
    dependencies=[('monitoramento_diario','0014_chat_recipient_date_index'),('busca_ativa','0022_comunicado_fila_ultimos_lancamentos_r25')]
    operations=[migrations.RunPython(publicar,retirar)]
